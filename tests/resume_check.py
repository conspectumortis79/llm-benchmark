import json
import shutil
import threading
import time
from http.server import ThreadingHTTPServer

from isolation import ROOT, call_api, clear_provider_env, isolate

TMP = isolate("llmbench-resume-")

import bench
from tasks import TASKS

clear_provider_env(bench.PROVIDERS)

T = {t["id"]: t for t in TASKS}
MATH_REFS = json.loads((ROOT / "checks" / "math" / "reference_answers.json").read_text(encoding="utf-8"))


class JsonProvider:
    def __init__(self, responses, model="resume-test"):
        self.responses = list(responses)
        self.model = model
        self.label = "Replay"

    def chat(self, messages, tools=None):
        content = "```json\n" + json.dumps(self.responses.pop(0), ensure_ascii=False) + "\n```"
        return {"content": content, "message": {"role": "assistant", "content": content}, "tokens": {"prompt": 500, "completion": 100, "total": 600, "estimated": False}, "cost": {"usd": 0.001, "source": "api"}}


def write_run(run):
    bench.RESULTS.mkdir(parents=True, exist_ok=True)
    (bench.RESULTS / f"{run['run']['id']}.json").write_text(json.dumps(run, ensure_ascii=False), encoding="utf-8")


def check_merge():
    ids = ["m_modular", "m_lcm", "m_inclusion"]
    completed = bench.run_code_task(JsonProvider([MATH_REFS["m_modular"]]), T["m_modular"], max_corrections=0)
    completed["sentinel"] = "keep-me"
    run_id = "20261213-000000-resume-test"
    partial = {
        "run": {"id": run_id, "model": "resume-test", "provider": "Replay", "provider_id": None, "timestamp": bench.now_iso(), "max_corrections": 3, "demo": False, "temperature": 0.2, "quick": False, "aborted": True},
        "tasks": [completed, {"id": "m_lcm", "title": T["m_lcm"]["title"], "error": "Abgebrochen"}, {"id": "m_inclusion", "title": T["m_inclusion"]["title"], "error": "Abgebrochen"}],
    }
    write_run(partial)
    result = bench.execute_run(JsonProvider([MATH_REFS["m_lcm"], MATH_REFS["m_inclusion"]]), [T[i] for i in ids], 3, False, False, 0.2, "", None, 0, resume=partial)
    assert result["run"]["id"] == run_id
    assert result["run"]["aborted"] is False
    assert len(result["tasks"]) == 3
    assert result["tasks"][0]["sentinel"] == "keep-me"
    assert result["tasks"][0]["quality"] == 100
    assert "error" not in result["tasks"][1] and result["tasks"][1]["quality"] == 100
    assert "error" not in result["tasks"][2] and result["tasks"][2]["quality"] == 100
    loaded = bench.load_run(run_id)
    assert loaded["run"]["aborted"] is False
    assert loaded["tasks"][0]["sentinel"] == "keep-me"
    print("PASS resume-merge (abgeschlossene Tasks bleiben, gleiche Run-ID)")


def check_load_deleted():
    try:
        bench.load_run("gibt-es-nicht-123")
        raise AssertionError("load_run hätte fehlschlagen müssen")
    except RuntimeError as err:
        assert "nicht gefunden" in str(err)
    try:
        bench.start_resume_job("gibt-es-nicht-123")
        raise AssertionError("start_resume_job hätte fehlschlagen müssen")
    except RuntimeError as err:
        assert "nicht gefunden" in str(err)
    print("PASS gelöschter Run nicht fortsetzbar")


def check_complete_not_resumable():
    run_id = "20261213-000001-complete"
    complete = {
        "run": {"id": run_id, "model": "resume-test", "provider": "Replay", "demo": False, "aborted": False, "max_corrections": 3, "temperature": 0.2, "quick": False},
        "tasks": [{"id": "m_modular", "title": T["m_modular"]["title"], "quality": 100, "success": True}],
    }
    write_run(complete)
    assert bench.run_pending_tasks(complete) == []
    try:
        bench.start_resume_job(run_id)
        raise AssertionError("vollständiger Run dürfte nicht fortsetzbar sein")
    except RuntimeError as err:
        assert "vollständig" in str(err)
    print("PASS vollständiger Run nicht fortsetzbar")


def check_resume_job_demo():
    demo_model = bench.DEMO_PROFILES[0]["model"]
    run_id = "20261213-000002-demo"
    partial = {
        "run": {"id": run_id, "model": demo_model, "provider": "demo", "demo": True, "aborted": True, "max_corrections": 3, "temperature": 0.2, "quick": True},
        "tasks": [{"id": "spring_sync", "title": T["spring_sync"]["title"], "error": "Abgebrochen"}],
    }
    write_run(partial)
    captured = {}
    original = bench.execute_run

    def fake_execute(provider, tasks, max_corrections, quick, demo, temperature=None, tag="", progress=None, timeout_min=0, resume=None):
        captured["resume_id"] = resume["run"]["id"]
        captured["tasks"] = [t["id"] for t in tasks]
        captured["model"] = provider.model
        return {"run": {**resume["run"], "aborted": False}, "tasks": resume["tasks"]}

    bench.execute_run = fake_execute
    try:
        bench.start_resume_job(run_id)
        deadline = time.time() + 10
        while time.time() < deadline:
            with bench.JOB_LOCK:
                done = bench.JOB and bench.JOB["done"]
            if done:
                break
            time.sleep(0.05)
        assert captured.get("resume_id") == run_id
        assert captured.get("tasks") == ["spring_sync"]
        assert captured.get("model") == demo_model
        with bench.JOB_LOCK:
            assert bench.JOB["resume_of"] == run_id
            assert bench.JOB["models"][demo_model]["status"] == "done"
    finally:
        bench.execute_run = original
    print("PASS resume-job (Demo, execute_run mit resume aufgerufen)")


def check_api():
    server = ThreadingHTTPServer(("127.0.0.1", 0), bench.ServeHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        status, err = call_api(base, "POST", "/api/resume", {})
        assert status == 400, (status, err)
        status, err = call_api(base, "POST", "/api/resume", {"run_id": "geloescht-xyz"})
        assert status == 404 and "nicht gefunden" in err["error"], (status, err)
        status, err = call_api(base, "POST", "/api/resume", {"run_id": "20261213-000001-complete"})
        assert status == 409 and "vollständig" in err["error"], (status, err)
        original = bench.start_resume_job
        bench.start_resume_job = lambda run_id, timeout_min=0: "fake-job-id"
        try:
            status, payload = call_api(base, "POST", "/api/resume", {"run_id": "20261213-000002-demo"})
            assert status == 200 and payload["job_id"] == "fake-job-id", (status, payload)
        finally:
            bench.start_resume_job = original
        print("PASS API /api/resume (400/404/409/200)")
    finally:
        server.shutdown()


def main():
    check_merge()
    check_load_deleted()
    check_complete_not_resumable()
    check_resume_job_demo()
    check_api()
    print("Alle Resume-Tests bestanden.")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
