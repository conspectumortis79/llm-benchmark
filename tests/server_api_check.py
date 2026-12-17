import json
import re
import shutil
import threading
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

from isolation import call_api, clear_provider_env, isolate

TMP = isolate("llmbench-apitest-")

import bench

clear_provider_env(bench.PROVIDERS)

RECORDED = []
RUNNING = []
RUNNING_LOCK = threading.Lock()
PEAK = [0]


def fake_execute_run(provider, tasks, max_corrections, quick, demo, temperature=None, tag="", progress=None, timeout_min=0):
    RECORDED.append(provider)
    with RUNNING_LOCK:
        RUNNING.append(provider.model)
        PEAK[0] = max(PEAK[0], len(RUNNING))
    time.sleep(0.3)
    with RUNNING_LOCK:
        RUNNING.remove(provider.model)
    return {"run": {"id": "fake-" + bench.slug(provider.model), "aborted": False}, "tasks": []}


bench.execute_run = fake_execute_run


def wait_job_done(base):
    deadline = time.time() + 15
    while time.time() < deadline:
        _, job = call_api(base, "GET", "/api/jobs")
        if job.get("done"):
            return job
        time.sleep(0.05)
    raise AssertionError("Job nicht fertig geworden")


def main():
    bench.save_config("sk-or-test", "https://openrouter.ai/api/v1")
    bench.save_config("sk-ds-test", "https://api.deepseek.com/v1", "deepseek")
    bench.save_config("sk-mm-test", provider="minimax")
    bench.save_config("sk-glm-test", provider="glm")
    bench.save_config("sk-kimi-test", provider="kimi")
    bench.MODELS_CACHE.write_text(json.dumps({"version": bench.MODELS_CACHE_VERSION, "providers": {
        "openrouter": {"fetched": bench.now_iso(), "models": [{"id": "deepseek/deepseek-chat", "name": "DeepSeek Chat", "context": 128000, "price_per_mtok": 0.28, "price_completion_per_mtok": 0.42}]},
        "deepseek": {"fetched": bench.now_iso(), "models": [{"id": "deepseek-flash", "name": "deepseek-flash", "context": 1000000, "price_per_mtok": 0.3, "price_completion_per_mtok": 1.2}]},
        "minimax": {"fetched": bench.now_iso(), "models": [{"id": "MiniMax-M4", "name": "MiniMax-M4", "context": 1000000, "price_per_mtok": 0.8, "price_completion_per_mtok": 3.1}]},
        "qwen_tokenplan": {"fetched": bench.now_iso(), "models": [{"id": "qwen4-max", "name": "qwen4-max", "context": 0}]},
        "glm": {"fetched": bench.now_iso(), "models": [{"id": "glm-5.4", "name": "glm-5.4", "context": 1000000, "price_per_mtok": 1.4, "price_completion_per_mtok": 4.4}]},
        "kimi": {"fetched": bench.now_iso(), "models": [{"id": "kimi-k3.1-pro", "name": "kimi-k3.1-pro", "context": 1048576, "price_per_mtok": 2.0, "price_completion_per_mtok": 10.0}]},
    }}), encoding="utf-8")

    server = ThreadingHTTPServer(("127.0.0.1", 0), bench.ServeHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}"

    status, cfg = call_api(base, "GET", "/api/config")
    assert status == 200
    assert cfg["has_key"] is True
    assert [p["id"] for p in cfg["providers"]] == bench.PROVIDER_ORDER
    assert cfg["providers"][1]["name"] == "MiniMax"
    assert cfg["providers"][3]["name"] == "Alibaba Cloud"
    assert cfg["providers"][3]["has_key"] is False
    assert cfg["providers"][3]["base_url"] == "https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
    print("PASS GET /api/config")

    status, cfg = call_api(base, "POST", "/api/config", {"provider": "qwen_tokenplan", "api_key": "sk-sp-test"})
    assert status == 200
    assert cfg["providers"][3]["has_key"] is True
    assert "…" in cfg["providers"][3]["masked"]
    status, err = call_api(base, "POST", "/api/config", {"provider": "nope", "api_key": "x"})
    assert status == 400 and "Unbekannter Anbieter" in err["error"]
    status, cfg = call_api(base, "POST", "/api/config", {"api_key": "sk-or-test"})
    assert status == 200 and cfg["providers"][0]["has_key"] is True
    print("PASS POST /api/config")

    status, payload = call_api(base, "GET", "/api/models")
    assert status == 200
    assert payload["errors"] == {}
    ids = {(m["provider"], m["id"]) for m in payload["models"]}
    assert ("minimax", "MiniMax-M4") in ids and ("deepseek", "deepseek-flash") in ids
    assert ("qwen_tokenplan", "qwen4-max") in ids
    assert ("glm", "glm-5.4") in ids and ("kimi", "kimi-k3.1-pro") in ids
    assert all(m["provider_name"] for m in payload["models"])
    print("PASS GET /api/models")

    status, payload = call_api(base, "POST", "/api/run", {"models": [{"id": "deepseek-flash", "provider": "deepseek"}, {"id": "MiniMax-M4", "provider": "minimax"}], "tasks": ["fractal_tree"], "quick": True})
    assert status == 200, payload
    job = wait_job_done(base)
    assert set(job["models"]) == {"deepseek-flash", "MiniMax-M4"}
    assert all(s["status"] == "done" for s in job["models"].values())
    assert len(RECORDED) == 2
    by_model = {p.model: p for p in RECORDED}
    assert by_model["deepseek-flash"].provider_id == "deepseek"
    assert by_model["deepseek-flash"].label == "DeepSeek"
    assert by_model["deepseek-flash"].api_key == "sk-ds-test"
    assert by_model["MiniMax-M4"].provider_id == "minimax"
    assert by_model["MiniMax-M4"].chat_path == "/text/chatcompletion_v2"
    assert by_model["MiniMax-M4"].label == "MiniMax"
    print("PASS POST /api/run mixed providers")

    RECORDED.clear()
    status, payload = call_api(base, "POST", "/api/run", {"models": ["deepseek-flash"], "tasks": ["fractal_tree"]})
    assert status == 200, payload
    wait_job_done(base)
    assert RECORDED[0].provider_id == "deepseek"
    print("PASS POST /api/run legacy string resolution")

    status, err = call_api(base, "POST", "/api/run", {"models": ["deepseek-flash", {"id": "deepseek-flash", "provider": "deepseek"}], "tasks": ["fractal_tree"]})
    assert status == 400 and "Doppelte" in err["error"]
    call_api(base, "POST", "/api/config", {"provider": "minimax", "api_key": ""})
    status, err = call_api(base, "POST", "/api/run", {"models": [{"id": "MiniMax-M4", "provider": "minimax"}], "tasks": ["fractal_tree"]})
    assert status == 400 and "Kein API-Key für MiniMax" in err["error"]
    status, err = call_api(base, "POST", "/api/run", {"models": [{"id": "x", "provider": "nope"}], "tasks": ["fractal_tree"]})
    assert status == 400 and "Unbekannter Anbieter" in err["error"]
    call_api(base, "POST", "/api/config", {"provider": "qwen_tokenplan", "api_key": "sk-qw-test"})
    status, err = call_api(base, "POST", "/api/run", {"models": [{"id": "qwen4-max", "provider": "qwen_tokenplan"}], "tasks": ["fractal_tree"]})
    assert status == 400 and "sk-sp-" in err["error"], err
    call_api(base, "POST", "/api/config", {"provider": "qwen_tokenplan", "api_key": "sk-sp-test"})
    print("PASS POST /api/run validierung")

    RECORDED.clear()
    status, payload = call_api(base, "POST", "/api/run", {"models": [{"id": "qwen4-max", "provider": "qwen_tokenplan"}], "tasks": ["fractal_tree"]})
    assert status == 200, payload
    wait_job_done(base)
    assert RECORDED[0].provider_id == "qwen_tokenplan"
    assert RECORDED[0].label == "Alibaba Cloud"
    assert RECORDED[0].base_url == "https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1"
    assert RECORDED[0].chat_path == "/chat/completions"
    print("PASS POST /api/run tokenplan")

    RECORDED.clear()
    status, payload = call_api(base, "POST", "/api/run", {"models": [{"id": "glm-5.4", "provider": "glm"}, {"id": "kimi-k3.1-pro", "provider": "kimi"}], "tasks": ["fractal_tree"], "quick": True, "temperature": 0.2})
    assert status == 200, payload
    wait_job_done(base)
    by_model = {p.model: p for p in RECORDED}
    assert by_model["glm-5.4"].provider_id == "glm"
    assert by_model["glm-5.4"].label == "Z.ai"
    assert by_model["glm-5.4"].base_url == "https://api.z.ai/api/paas/v4"
    assert by_model["glm-5.4"].chat_path == "/chat/completions"
    assert by_model["kimi-k3.1-pro"].provider_id == "kimi"
    assert by_model["kimi-k3.1-pro"].label == "Moonshot AI"
    assert by_model["kimi-k3.1-pro"].base_url == "https://api.moonshot.ai/v1"
    assert by_model["kimi-k3.1-pro"].chat_path == "/chat/completions"
    print("PASS POST /api/run glm kimi")

    RECORDED.clear()
    status, payload = call_api(base, "POST", "/api/run", {"models": [{"id": "deepseek-flash", "provider": "deepseek"}], "tasks": ["a_files", "c_needle"], "quick": True})
    assert status == 200, payload
    job = wait_job_done(base)
    assert set(job["models"]) == {"deepseek-flash"}
    print("PASS POST /api/run neue Gruppen")

    call_api(base, "POST", "/api/config", {"provider": "minimax", "api_key": "sk-mm-test"})
    status, err = call_api(base, "POST", "/api/run", {"models": [{"id": "MiniMax-M4", "provider": "minimax"}], "tasks": ["fractal_tree"], "temperature": 1.5})
    assert status == 400 and "MiniMax" in err["error"] and "(0, 1]" in err["error"], err
    status, err = call_api(base, "POST", "/api/run", {"models": [{"id": "qwen4-max", "provider": "qwen_tokenplan"}], "tasks": ["fractal_tree"], "temperature": 2.0})
    assert status == 400 and "Alibaba Cloud" in err["error"], err
    status, err = call_api(base, "POST", "/api/run", {"models": [{"id": "glm-5.4", "provider": "glm"}], "tasks": ["fractal_tree"], "temperature": 1.5})
    assert status == 400 and "Z.ai" in err["error"] and "[0, 1]" in err["error"], err
    status, err = call_api(base, "POST", "/api/run", {"models": [{"id": "qwen4-max", "provider": "qwen"}], "tasks": ["fractal_tree"]})
    assert status == 400 and "Unbekannter Anbieter: qwen" in err["error"], err
    status, payload = call_api(base, "POST", "/api/run", {"models": [{"id": "MiniMax-M4", "provider": "minimax"}], "tasks": ["fractal_tree"], "temperature": 1.0})
    assert status == 200, payload
    wait_job_done(base)
    print("PASS POST /api/run temperatur")

    status, payload = call_api(base, "POST", "/api/run", {"models": ["demo-fast-coder"], "demo": True, "tasks": ["fractal_tree"]})
    assert status == 200, payload
    job = wait_job_done(base)
    assert job["models"]["demo-fast-coder"]["status"] == "done"
    print("PASS POST /api/run demo")

    assert bench.MAX_PARALLEL == 6
    app = (bench.ROOT / "web" / "app.js").read_text(encoding="utf-8")
    assert int(re.search(r"const MAX_MODELS = (\d+);", app).group(1)) == bench.MAX_PARALLEL
    limit = [{"id": f"parallel-{i}", "provider": "openrouter"} for i in range(bench.MAX_PARALLEL)]
    RECORDED.clear()
    PEAK[0] = 0
    status, payload = call_api(base, "POST", "/api/run", {"models": limit, "tasks": ["fractal_tree"]})
    assert status == 200, payload
    job = wait_job_done(base)
    assert len(job["models"]) == bench.MAX_PARALLEL and all(s["status"] == "done" for s in job["models"].values()), job
    assert len(RECORDED) == bench.MAX_PARALLEL and PEAK[0] == bench.MAX_PARALLEL, (len(RECORDED), PEAK[0])
    status, err = call_api(base, "POST", "/api/run", {"models": limit + [{"id": "parallel-extra", "provider": "openrouter"}], "tasks": ["fractal_tree"]})
    assert status == 400 and f"Maximal {bench.MAX_PARALLEL} Modelle" in err["error"], (status, err)
    print(f"PASS POST /api/run {bench.MAX_PARALLEL} Modelle parallel, {bench.MAX_PARALLEL + 1} abgelehnt")

    status, err = call_api(base, "GET", "/api/export")
    assert status == 400 and "Keine Ergebnisse" in err["error"], err
    bench.RESULTS.mkdir(parents=True, exist_ok=True)
    result = {"run": {"id": "export-test", "model": "demo-fast-coder", "provider": "demo", "timestamp": bench.now_iso(), "demo": True}, "tasks": [{"id": "fractal_tree", "title": "Fractal", "lang": "python", "quality": 100, "success": True, "shots": {"a": None, "b": None}}]}
    (bench.RESULTS / "export-test.json").write_text(json.dumps(result), encoding="utf-8")
    request = urllib.request.Request(base + "/api/export?filename=test%20export.html")
    with urllib.request.urlopen(request, timeout=30) as response:
        assert response.status == 200
        disposition = response.headers.get("Content-Disposition", "")
        assert "attachment" in disposition and "test-export.html" in disposition, disposition
        html = response.read().decode("utf-8")
    assert html.startswith("<!DOCTYPE html>")
    assert "window.BENCH_DATA" in html and "export-mode" in html and "export.badge" in html
    assert "<script src=" not in html
    (bench.RESULTS / "export-test.json").unlink()
    print("PASS GET /api/export")

    server.shutdown()
    print("Alle API-Tests bestanden.")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
