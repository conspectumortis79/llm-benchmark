import json
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from isolation import call_api, clear_provider_env, isolate

TMP = isolate("llmbench-robust-")

import bench

clear_provider_env(bench.PROVIDERS)

CHAT_OK = json.dumps({"choices": [{"message": {"content": "ok"}, "finish_reason": "stop"}], "usage": {"prompt_tokens": 1, "completion_tokens": 1}}).encode("utf-8")


class CountingHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    hits = []
    delay = 0.0
    drop_after_response = False

    def log_message(self, *args):
        pass

    def do_POST(self):
        type(self).hits.append(time.time())
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        time.sleep(type(self).delay)
        try:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(CHAT_OK)))
            self.end_headers()
            self.wfile.write(CHAT_OK)
        except OSError:
            return
        self.close_connection = type(self).drop_after_response


def serve(handler):
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}/v1"


def check_large_tool_output():
    command = [sys.executable, "-c", "import json; print('x' * 300000); print(json.dumps({'passed': 1, 'total': 1}))"]
    report, stderr, duration = bench.run_tool_process(command, 20, 0.1, "Test-Timeout")
    assert report == {"passed": 1, "total": 1}, (report, stderr)
    assert duration < 10, duration
    print("PASS grosse Tool-Ausgabe ohne Pipe-Deadlock")


def check_large_static_report():
    lines = ["<!DOCTYPE html><html><head><style>"]
    lines += [f".c{i} {{ colr: red; color: #zzz; }}" for i in range(150)]
    lines.append("</style></head><body><canvas id=c></canvas><script>")
    lines += [f"var unused{i} = eval('{i}'); document.body.innerHTML = unused{i};" for i in range(300)]
    lines.append("</script></body></html>")
    html_path = Path(TMP) / "messy.html"
    html_path.write_text("\n".join(lines), encoding="utf-8")
    report = bench.run_static_check(html_path)
    assert report.get("ok") is True, report.get("error")
    assert report["scores"]["static"] == 0
    assert report["duration_s"] < 55, report["duration_s"]
    print("PASS grosser Statik-Bericht kommt vollständig an")


def check_no_retry_after_timeout():
    CountingHandler.hits = []
    CountingHandler.delay = 2.5
    CountingHandler.drop_after_response = False
    server, base = serve(CountingHandler)
    try:
        provider = bench.OpenAIProvider("m", base, "k", 0.2, 1, provider_id="openrouter")
        started = time.time()
        try:
            provider.chat([{"role": "user", "content": "hi"}])
            raise AssertionError("Timeout erwartet")
        except RuntimeError as err:
            assert "API nicht erreichbar" in str(err), err
        assert time.time() - started < 2.0
        time.sleep(0.3)
        assert len(CountingHandler.hits) == 1, len(CountingHandler.hits)
    finally:
        server.shutdown()
    print("PASS kein doppelter Chat-Request nach Lese-Timeout")


def check_retry_on_stale_keep_alive():
    CountingHandler.hits = []
    CountingHandler.delay = 0.0
    CountingHandler.drop_after_response = True
    server, base = serve(CountingHandler)
    try:
        provider = bench.OpenAIProvider("m", base, "k", 0.2, 5, provider_id="openrouter")
        assert provider.chat([{"role": "user", "content": "eins"}])["content"] == "ok"
        time.sleep(0.2)
        assert provider.chat([{"role": "user", "content": "zwei"}])["content"] == "ok"
        assert len(CountingHandler.hits) == 2, len(CountingHandler.hits)
    finally:
        server.shutdown()
    print("PASS veraltete Keep-Alive-Verbindung wird neu aufgebaut")


def check_corrupt_run_file():
    bench.RESULTS.mkdir(parents=True, exist_ok=True)
    (bench.RESULTS / "broken-run.json").write_text('{"run": {"id": "broken-run"}, "tasks": [', encoding="utf-8")
    (bench.RESULTS / "shapeless-run.json").write_text('{"run": {"id": "shapeless-run"}, "tasks": [{"title": "ohne id"}]}', encoding="utf-8")
    for run_id, fragment in (("broken-run", "beschädigt"), ("shapeless-run", "ungültiges Run-Format")):
        try:
            bench.load_run(run_id)
            raise AssertionError("load_run hätte fehlschlagen müssen")
        except RuntimeError as err:
            assert fragment in str(err), err
    server = ThreadingHTTPServer(("127.0.0.1", 0), bench.ServeHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        status, payload = call_api(f"http://127.0.0.1:{server.server_address[1]}", "POST", "/api/resume", {"run_id": "broken-run"})
        assert status == 409 and "beschädigt" in payload["error"], (status, payload)
    finally:
        server.shutdown()
    print("PASS beschädigte Run-Datei liefert 409 statt Verbindungsabbruch")


class SlowAbortProvider:
    def __init__(self):
        self.model = "slow-abort"
        self.label = "Test"
        self.aborted = False
        self._conn = None
        self.chats = 0

    def abort(self):
        time.sleep(0.4)
        self.aborted = True

    def chat(self, messages, tools=None):
        if self.aborted:
            raise RuntimeError("Abgebrochen")
        self.chats += 1
        return {"content": "", "tokens": {"prompt": 1, "completion": 1, "total": 2, "estimated": False}, "cost": {"usd": None, "source": None}}


def check_timeout_abort_race():
    def fake_run_code_task(provider, task, max_corrections, tag="", progress=None):
        if task["id"] == "hangs":
            while True:
                bench.check_task_timeout(provider)
                time.sleep(0.01)
        time.sleep(0.6)
        provider.chat([])
        return {"id": task["id"], "title": task["title"], "quality": 100, "success": True, "static_quality": 100, "tokens": {"total": 2}, "cost": {"usd": None}, "duration_s": 0.0, "corrections": 0}

    original = bench.run_code_task
    bench.run_code_task = fake_run_code_task
    try:
        tasks = [{"id": "hangs", "title": "Hängt", "lang": "math"}, {"id": "next", "title": "Danach", "lang": "math"}]
        provider = SlowAbortProvider()
        run = bench.execute_run(provider, tasks, 0, True, False, 0.2, "", None, 0.02)
    finally:
        bench.run_code_task = original
    assert run["tasks"][0]["error"].startswith("Timeout nach"), run["tasks"][0]
    assert "error" not in run["tasks"][1], run["tasks"][1]
    assert provider.chats == 1 and provider.aborted is False
    print("PASS Task-Timeout blockiert die nächste Aufgabe nicht")


def main():
    check_large_tool_output()
    check_large_static_report()
    check_no_retry_after_timeout()
    check_retry_on_stale_keep_alive()
    check_corrupt_run_file()
    check_timeout_abort_race()
    print("Alle Robustheits-Tests bestanden.")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
