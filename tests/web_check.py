import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
from http.server import ThreadingHTTPServer

from isolation import clear_provider_env, isolate

TMP = isolate("llmbench-webtest-")

import bench

clear_provider_env(bench.PROVIDERS)

BROWSER_PATTERNS = (
    "~/Library/Caches/ms-playwright/chromium_headless_shell-*/chrome-*/*headless*shell",
    "~/.cache/ms-playwright/chromium_headless_shell-*/chrome-*/*headless*shell",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome",
)


def find_browser():
    if os.environ.get("CHROME_PATH"):
        return os.environ["CHROME_PATH"]
    for pattern in BROWSER_PATTERNS:
        matches = sorted(glob.glob(os.path.expanduser(pattern)), reverse=True)
        if matches:
            return matches[0]
    return None


def task_result(task_id, title):
    return {"id": task_id, "title": title, "quality": 100, "success": True, "static_quality": 90, "tokens": {"prompt": 10, "completion": 10, "total": 20, "estimated": False}, "cost": {"usd": 0.001, "estimated": False}, "duration_s": 1.0, "corrections": 0, "first_try": True, "attempts": [], "final_code": "", "shots": {"a": None, "b": None}}


def write_run(run_id, model, tasks):
    bench.RESULTS.mkdir(parents=True, exist_ok=True)
    run = {"run": {"id": run_id, "model": model, "provider": "Test", "timestamp": bench.now_iso(), "aborted": False, "demo": False}, "tasks": tasks}
    (bench.RESULTS / f"{run_id}.json").write_text(json.dumps(run), encoding="utf-8")


def dump_dom(browser, url):
    profile = tempfile.mkdtemp(prefix="llmbench-webprofile-")
    command = [browser, "--headless", "--disable-gpu", f"--user-data-dir={profile}", "--enable-logging=stderr", "--v=0", "--virtual-time-budget=3000", "--dump-dom", url]
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        command.insert(1, "--no-sandbox")
    try:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=60)
        return proc.stdout, [line for line in proc.stderr.splitlines() if ":CONSOLE" in line]
    finally:
        shutil.rmtree(profile, ignore_errors=True)


def main():
    browser = find_browser()
    if not browser:
        print("SKIP Web-Tests: kein Chromium/Chrome gefunden (CHROME_PATH setzen)")
        return
    write_run("20261214-000001-physics", "physics-model", [task_result("spring_sync", "Federn / Schwerpunkt-Animation")])
    write_run("20261214-000002-coding", "coding-model", [task_result("py_sheet", "Tabellen-Engine (Build + Feature)")])
    bench.rebuild_data()
    bench.JOB = {"id": "20261214-000000", "started": bench.now_iso(), "demo": False, "done": True, "cancel_requested": False, "models": {"physics-model": {"status": "done", "completed": 1, "total": 1, "current": None, "run_id": None, "error": None}}}
    server = ThreadingHTTPServer(("127.0.0.1", 0), bench.ServeHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        dom, console = dump_dom(browser, f"http://127.0.0.1:{server.server_address[1]}/index.html")
    finally:
        server.shutdown()
    assert not [line for line in console if "Uncaught" in line or "Error" in line], console
    assert "physics-model" in dom and 'class="lb-row"' in dom, "Übersicht wurde nicht gerendert"
    print("PASS Report rendert ohne JavaScript-Fehler")
    toast = re.search(r'<div class="toast" id="toast"[^>]*>', dom)
    assert toast, dom[-500:]
    assert "hidden" in toast.group(0), toast.group(0)
    print("PASS kein falscher Fertig-Toast beim Laden nach einem beendeten Job")
    runs_table = re.search(r'<table class="runs-table" id="runs">(.*?)</table>', dom, re.S)
    assert runs_table, "Verlaufstabelle fehlt"
    assert 'data-run="20261214-000001-physics"' in runs_table.group(1)
    assert 'data-run="20261214-000002-coding"' not in runs_table.group(1)
    print("PASS Verlauf folgt der aktiven Gruppe")
    print("Alle Web-Tests bestanden.")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
