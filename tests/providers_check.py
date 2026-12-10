import json
import os
import shutil
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="llmbench-provtest-")
os.environ["LLMBENCH_DATA_DIR"] = TMP
os.environ["LLMBENCH_SHOTS_DIR"] = TMP + "/shots"
for name in ("OPENROUTER_API_KEY", "OPENROUTER_BASE_URL", "MINIMAX_API_KEY", "DEEPSEEK_API_KEY", "TOKEN_PLAN_API_KEY", "QWEN_TOKEN_PLAN_API_KEY", "GLM_API_KEY", "ZAI_API_KEY", "KIMI_API_KEY", "MOONSHOT_API_KEY", "OPENAI_API_KEY", "OPENAI_BASE_URL"):
    os.environ.pop(name, None)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bench

REQUESTS = []
TOOL_CALLS = []
REQ_LOCK = threading.Lock()


class MockHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send_json(self, code, obj):
        raw = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        auth = self.headers.get("Authorization", "")
        with REQ_LOCK:
            REQUESTS.append(("GET", self.path, auth))
        if self.path == "/v1/models":
            if auth == "Bearer sk-or-test":
                data = {"data": [{"id": "deepseek/deepseek-chat", "name": "DeepSeek Chat", "context_length": 128000, "pricing": {"prompt": "0.00000028", "completion": "0.00000042"}}]}
            elif auth == "Bearer sk-ds-test":
                data = {"data": [{"id": "deepseek-flash"}, {"id": "deepseek-v4-pro"}]}
            elif auth == "Bearer sk-sp-test":
                data = {"data": [{"id": "qwen4-max"}, {"id": "deepseek-v4-pro"}]}
            elif auth == "Bearer sk-mm-test":
                data = {"data": [{"id": "MiniMax-M4"}, {"id": "MiniMax-M3.1-Flash"}, {"id": "MiniMax-M3"}]}
            elif auth == "Bearer sk-kimi-test":
                data = {"data": [{"id": "kimi-k3.1-pro"}, {"id": "kimi-k3.1-pro-highspeed"}, {"id": "kimi-k3"}]}
            else:
                self.send_json(401, {"error": "bad key"})
                return
            self.send_json(200, data)
        elif self.path in ("/v1/user/balance", "/user/balance"):
            if auth != "Bearer sk-ds-test":
                self.send_json(401, {"error": "bad key"})
                return
            self.send_json(200, {"is_available": True, "balance_infos": [{"currency": "CNY", "total_balance": "110.00", "granted_balance": "10.00", "topped_up_balance": "100.00"}]})
        elif self.path == "/v1/users/me/balance":
            if auth != "Bearer sk-kimi-test":
                self.send_json(401, {"error": "bad key"})
                return
            self.send_json(200, {"code": 0, "data": {"available_balance": 49.5, "voucher_balance": 46.5, "cash_balance": 3.0}, "scode": "0x0", "status": True})
        elif self.path == "/bad/models":
            self.send_json(401, {"error": "bad key"})
        elif self.path == "/empty/models":
            self.send_json(200, {"object": "list", "data": []})
        else:
            self.send_json(404, {})

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        with REQ_LOCK:
            REQUESTS.append(("POST", self.path, body.get("model"), "temperature" in body))
        if self.path == "/v1/text/chatcompletion_v2":
            if body.get("model") == "bad-model":
                self.send_json(200, {"base_resp": {"status_code": 1004, "status_msg": "auth failed"}})
                return
            self.send_json(200, {
                "base_resp": {"status_code": 0, "status_msg": ""},
                "choices": [{"finish_reason": "stop", "message": {"content": "```html\n<p>minimax ok</p>\n```"}}],
                "usage": {"total_tokens": 15},
            })
        elif self.path == "/v1/chat/completions":
            if body.get("tools") and body.get("model") == "agent-tool-model":
                with REQ_LOCK:
                    TOOL_CALLS.append(body)
                    round_no = len(TOOL_CALLS)
                if round_no == 1:
                    self.send_json(200, {
                        "choices": [{"finish_reason": "tool_calls", "message": {"role": "assistant", "content": None, "tool_calls": [{"id": "call_1", "type": "function", "function": {"name": "write_file", "arguments": "{\"path\": \"/x.txt\", \"content\": \"ok\"}"}}]}}],
                        "usage": {"prompt_tokens": 30, "completion_tokens": 12, "total_tokens": 42},
                    })
                else:
                    self.send_json(200, {
                        "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "```json\n{\"steps\": [], \"answer\": {}}\n```"}}],
                        "usage": {"prompt_tokens": 60, "completion_tokens": 18, "total_tokens": 78},
                    })
                return
            if body.get("model") == "truncated-model":
                self.send_json(200, {
                    "choices": [{"finish_reason": "length", "message": {"content": "<html><body>abgeschn"}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
                })
                return
            self.send_json(200, {
                "choices": [{"finish_reason": "stop", "message": {"content": "hallo welt"}}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
            })
        else:
            self.send_json(404, {})


def count_model_requests(auth):
    with REQ_LOCK:
        return sum(1 for method, path, a in REQUESTS if method == "GET" and path == "/v1/models" and a == auth)


def expect_runtime_error(fn, fragment):
    try:
        fn()
    except RuntimeError as err:
        assert fragment in str(err), f"erwartet '{fragment}' in Fehler, bekommen: {err}"
        return
    raise AssertionError(f"erwartet RuntimeError mit '{fragment}', kein Fehler aufgetreten")


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), MockHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_address[1]}/v1"

    os.environ["DEEPSEEK_API_KEY"] = "sk-env-ds"
    cfg = bench.load_config()
    assert cfg["providers"]["deepseek"]["api_key"] == "sk-env-ds"
    assert cfg["providers"]["deepseek"]["from_file"] is False
    assert cfg["has_any_key"] is True
    os.environ.pop("DEEPSEEK_API_KEY")
    print("PASS env-fallback")

    bench.CONFIG.write_text(json.dumps({"api_key": "sk-or-legacy"}), encoding="utf-8")
    cfg = bench.load_config()
    assert cfg["providers"]["openrouter"]["api_key"] == "sk-or-legacy"
    assert cfg["providers"]["openrouter"]["from_file"] is True
    assert cfg["api_key"] == "sk-or-legacy"
    assert cfg["providers"]["minimax"]["api_key"] == ""
    print("PASS legacy-config")

    bench.save_config("sk-or-test", base)
    bench.save_config("sk-mm-test", base, "minimax")
    bench.save_config("sk-ds-test", base, "deepseek")
    bench.save_config("sk-sp-test", base, "qwen_tokenplan")
    bench.save_config("sk-glm-test", base, "glm")
    bench.save_config("sk-kimi-test", base, "kimi")
    cfg = bench.load_config()
    assert all(cfg["providers"][pid]["api_key"] for pid in bench.PROVIDER_ORDER)
    stored = json.loads(bench.CONFIG.read_text(encoding="utf-8"))
    assert stored["api_key"] == "sk-or-test"
    assert stored["providers"]["deepseek"]["api_key"] == "sk-ds-test"
    expect_runtime_error(lambda: bench.save_config("x", provider="nope"), "Unbekannter Anbieter: nope")
    print("PASS save-config-providers")

    models, errors = bench.fetch_models()
    assert errors == {}, errors
    by_id = {(m["provider"], m["id"]): m for m in models}
    assert ("openrouter", "deepseek/deepseek-chat") in by_id
    assert ("deepseek", "deepseek-flash") in by_id
    assert ("qwen_tokenplan", "qwen4-max") in by_id
    assert ("qwen_tokenplan", "deepseek-v4-pro") in by_id
    assert by_id[("qwen_tokenplan", "qwen4-max")]["provider_name"] == "Qwen Cloud Token Plan"
    assert "price_per_mtok" not in by_id[("qwen_tokenplan", "qwen4-max")]
    assert ("minimax", "MiniMax-M4") in by_id
    assert ("minimax", "MiniMax-M3.1-Flash") in by_id
    assert by_id[("minimax", "MiniMax-M4")]["price_per_mtok"] == 0.8
    assert by_id[("minimax", "MiniMax-M4")]["price_completion_per_mtok"] == 3.1
    assert by_id[("minimax", "MiniMax-M4")]["context"] == 1000000
    assert by_id[("minimax", "MiniMax-M3.1-Flash")]["price_per_mtok"] == 0.15
    assert by_id[("minimax", "MiniMax-M3.1-Flash")]["price_completion_per_mtok"] == 0.6
    assert by_id[("deepseek", "deepseek-flash")]["price_per_mtok"] == 0.3
    assert by_id[("deepseek", "deepseek-flash")]["price_completion_per_mtok"] == 1.2
    assert by_id[("deepseek", "deepseek-flash")]["context"] == 1000000
    assert ("glm", "glm-5.4") in by_id
    assert by_id[("glm", "glm-5.4")]["price_per_mtok"] == 1.4
    assert by_id[("glm", "glm-5.4")]["price_completion_per_mtok"] == 4.4
    assert by_id[("glm", "glm-5.4")]["context"] == 1000000
    assert by_id[("glm", "glm-5.3-flash")]["price_per_mtok"] == 0.15
    assert count_model_requests("Bearer sk-glm-test") == 0
    assert ("kimi", "kimi-k3.1-pro") in by_id
    assert by_id[("kimi", "kimi-k3.1-pro")]["price_per_mtok"] == 2.0
    assert by_id[("kimi", "kimi-k3.1-pro")]["price_completion_per_mtok"] == 10.0
    assert by_id[("kimi", "kimi-k3.1-pro")]["context"] == 1048576
    assert by_id[("kimi", "kimi-k3")]["price_per_mtok"] == 3.0
    assert by_id[("openrouter", "deepseek/deepseek-chat")]["price_per_mtok"] == 0.28
    assert by_id[("minimax", "MiniMax-M4")]["provider_name"] == "MiniMax"
    assert [m["provider"] for m in models] == sorted([m["provider"] for m in models], key=bench.PROVIDER_ORDER.index)
    cache = json.loads(bench.MODELS_CACHE.read_text(encoding="utf-8"))
    assert cache["version"] == bench.MODELS_CACHE_VERSION
    assert set(cache["providers"]) == set(bench.PROVIDER_ORDER)
    print("PASS fetch-models-merged")

    before = count_model_requests("Bearer sk-ds-test")
    again, errors = bench.fetch_models()
    assert errors == {}
    assert len(again) == len(models)
    assert count_model_requests("Bearer sk-ds-test") == before
    print("PASS cache-reuse")

    assert bench.model_pricing("deepseek-flash", "deepseek") == {"prompt": 0.3, "completion": 1.2}
    assert bench.model_pricing("MiniMax-M3.1-Flash", "minimax") == {"prompt": 0.15, "completion": 0.6}
    assert bench.model_pricing("deepseek-flash") == {"prompt": 0.3, "completion": 1.2}
    assert bench.model_pricing("qwen4-max", "qwen_tokenplan") is None
    assert bench.model_pricing("deepseek-flash", "openrouter") is None
    assert bench.model_pricing("deepseek/deepseek-chat", "deepseek") is None
    assert bench.model_pricing("gibt-es-nicht") is None
    print("PASS model-pricing")

    provider = bench.OpenAIProvider("deepseek-flash", base, "sk-ds-test", 0.2, 10, provider_id="deepseek", label="DeepSeek")
    result = provider.chat([{"role": "user", "content": "hi"}])
    assert result["content"] == "hallo welt"
    assert result["cost"]["source"] == "estimated"
    assert result["cost"]["usd"] > 0
    assert provider.label == "DeepSeek"
    print("PASS chat-deepseek")

    qwen = bench.OpenAIProvider("qwen4-max", base, "sk-sp-test", 0.2, 10, provider_id="qwen_tokenplan")
    result = qwen.chat([{"role": "user", "content": "hi"}])
    assert result["cost"] == {"usd": None, "source": None}
    assert result["tokens"]["estimated"] is False
    print("PASS chat-ohne-preise")

    truncated = bench.OpenAIProvider("truncated-model", base, "sk-ds-test", 0.2, 10, provider_id="deepseek")
    expect_runtime_error(lambda: truncated.chat([{"role": "user", "content": "hi"}]), "finish_reason=length")
    print("PASS chat-truncation")

    mm = bench.OpenAIProvider("MiniMax-M3.1-Flash", base, "sk-mm-test", 0.2, 10, provider_id="minimax")
    assert mm.chat_path == "/text/chatcompletion_v2"
    result = mm.chat([{"role": "user", "content": "hi"}])
    assert "minimax ok" in result["content"]
    assert result["tokens"]["estimated"] is True
    assert result["tokens"]["total"] == 15
    bad = bench.OpenAIProvider("bad-model", base, "sk-mm-test", 0.2, 10, provider_id="minimax")
    expect_runtime_error(lambda: bad.chat([{"role": "user", "content": "hi"}]), "1004")
    print("PASS chat-minimax")

    glm = bench.OpenAIProvider("glm-5.4", base, "sk-glm-test", 0.2, 10, provider_id="glm")
    result = glm.chat([{"role": "user", "content": "hi"}])
    assert result["content"] == "hallo welt"
    assert result["cost"]["source"] == "estimated"
    assert result["cost"]["usd"] > 0
    kimi = bench.OpenAIProvider("kimi-k3.1-pro", base, "sk-kimi-test", 0.2, 10, provider_id="kimi")
    result = kimi.chat([{"role": "user", "content": "hi"}])
    assert result["content"] == "hallo welt"
    assert result["cost"]["usd"] > 0
    with REQ_LOCK:
        glm_posts = [r for r in REQUESTS if r[0] == "POST" and r[2] == "glm-5.4"]
        kimi_posts = [r for r in REQUESTS if r[0] == "POST" and r[2] == "kimi-k3.1-pro"]
    assert glm_posts and all(r[3] is True for r in glm_posts)
    assert kimi_posts and all(r[3] is False for r in kimi_posts)
    print("PASS chat-glm-kimi")

    bench.validate_temperature("minimax", 0.2)
    bench.validate_temperature("deepseek", 2.0)
    bench.validate_temperature("qwen_tokenplan", 1.9)
    bench.validate_temperature("openrouter", 1.7)
    expect_runtime_error(lambda: bench.validate_temperature("minimax", 1.5), "MiniMax")
    expect_runtime_error(lambda: bench.validate_temperature("minimax", 0), "MiniMax")
    expect_runtime_error(lambda: bench.validate_temperature("qwen_tokenplan", 2.0), "Qwen Cloud Token Plan")
    expect_runtime_error(lambda: bench.validate_temperature("deepseek", 2.5), "DeepSeek")
    expect_runtime_error(lambda: bench.validate_temperature("deepseek", float("nan")), "endliche Zahl")
    bench.validate_temperature("glm", 0.0)
    bench.validate_temperature("glm", 1.0)
    expect_runtime_error(lambda: bench.validate_temperature("glm", 1.5), "GLM")
    bench.validate_temperature("kimi", 0.2)
    bench.validate_temperature("kimi", 2.5)
    print("PASS temperatur-validierung")

    bench.validate_provider_key("qwen_tokenplan", "sk-sp-test")
    bench.validate_provider_key("deepseek", "sk-ds-test")
    expect_runtime_error(lambda: bench.validate_provider_key("qwen_tokenplan", "sk-ds-test"), "sk-sp-")
    print("PASS key-prefix")

    cfg = bench.load_config()
    specs = bench.resolve_model_specs([{"id": "deepseek-flash", "provider": "deepseek"}], cfg)
    assert specs == [{"id": "deepseek-flash", "provider": "deepseek"}]
    specs = bench.resolve_model_specs([{"id": "qwen4-max", "provider": "qwen_tokenplan"}], cfg)
    assert specs == [{"id": "qwen4-max", "provider": "qwen_tokenplan"}]
    bench.save_config("sk-ds-test", provider="qwen_tokenplan")
    cfg = bench.load_config()
    expect_runtime_error(lambda: bench.resolve_model_specs([{"id": "qwen4-max", "provider": "qwen_tokenplan"}], cfg), "sk-sp-")
    bench.save_config("sk-sp-test", provider="qwen_tokenplan")
    cfg = bench.load_config()
    specs = bench.resolve_model_specs(["qwen4-max"], cfg)
    assert specs == [{"id": "qwen4-max", "provider": "qwen_tokenplan"}]
    specs = bench.resolve_model_specs(["unbekanntes-modell"], cfg)
    assert specs == [{"id": "unbekanntes-modell", "provider": "openrouter"}]
    expect_runtime_error(lambda: bench.resolve_model_specs([{"id": "x", "provider": "nope"}], cfg), "Unbekannter Anbieter: nope")
    expect_runtime_error(lambda: bench.resolve_model_specs(["deepseek-flash", {"id": "deepseek-flash", "provider": "deepseek"}], cfg), "Doppelte Modell-IDs")
    bench.save_config("", provider="minimax")
    cfg = bench.load_config()
    expect_runtime_error(lambda: bench.resolve_model_specs([{"id": "MiniMax-M4", "provider": "minimax"}], cfg), "Kein API-Key für MiniMax konfiguriert")
    bench.save_config("sk-mm-test", provider="minimax")
    print("PASS resolve-model-specs")

    shared = [{"id": "shared-model", "name": "shared-model", "context": 0, "price_per_mtok": 1.0, "price_completion_per_mtok": 1.0}]
    bench.MODELS_CACHE.write_text(json.dumps({"version": bench.MODELS_CACHE_VERSION, "providers": {
        "deepseek": {"fetched": bench.now_iso(), "models": shared},
        "qwen_tokenplan": {"fetched": bench.now_iso(), "models": shared},
        "minimax": {"fetched": bench.now_iso(), "models": [{"id": "MiniMax-M4", "name": "MiniMax-M4", "context": 1000000, "price_per_mtok": 0.8, "price_completion_per_mtok": 3.1}]},
    }}), encoding="utf-8")
    bench.save_config("", provider="deepseek")
    cfg = bench.load_config()
    specs = bench.resolve_model_specs(["shared-model"], cfg)
    assert specs == [{"id": "shared-model", "provider": "qwen_tokenplan"}], specs
    assert bench.model_pricing("shared-model", "minimax") is None
    assert bench.model_pricing("shared-model", "qwen_tokenplan") == {"prompt": 1.0, "completion": 1.0}
    bench.save_config("sk-ds-test", base, "deepseek")
    print("PASS resolve-model-specs-key-aware")

    bench.save_config("sk-ds-test", base, "deepseek")
    models, errors = bench.fetch_models(refresh=True)
    assert errors == {}, errors
    bench.save_config("sk-bad", base.replace("/v1", "/bad"), "deepseek")
    models, errors = bench.fetch_models(refresh=True)
    assert "deepseek" in errors
    assert any(m["provider"] == "deepseek" and m["id"] == "deepseek-flash" for m in models)
    bench.save_config("sk-ds-test", base, "deepseek")
    models, errors = bench.fetch_models(refresh=True)
    assert errors == {}
    print("PASS partial-fetch-errors")

    cache = json.loads(bench.MODELS_CACHE.read_text(encoding="utf-8"))
    cache["providers"].pop("qwen_tokenplan", None)
    bench.MODELS_CACHE.write_text(json.dumps(cache), encoding="utf-8")
    bench.save_config("sk-sp-test", base.replace("/v1", "/bad"), "qwen_tokenplan")
    models, errors = bench.fetch_models(refresh=True)
    assert "qwen_tokenplan" in errors
    assert [m for m in models if m["provider"] == "qwen_tokenplan"] == []
    bench.save_config("sk-sp-test", base, "qwen_tokenplan")
    models, errors = bench.fetch_models(refresh=True)
    assert errors == {}
    tokenplan = [m for m in models if m["provider"] == "qwen_tokenplan"]
    assert {m["id"] for m in tokenplan} == {"qwen4-max", "deepseek-v4-pro"}
    assert all("price_per_mtok" not in m and "price_completion_per_mtok" not in m for m in tokenplan)
    assert bench.model_pricing("qwen4-max", "qwen_tokenplan") is None
    print("PASS tokenplan-live-modelle")

    cache = json.loads(bench.MODELS_CACHE.read_text(encoding="utf-8"))
    cache["providers"].pop("qwen_tokenplan", None)
    bench.MODELS_CACHE.write_text(json.dumps(cache), encoding="utf-8")
    bench.save_config("sk-sp-test", base.replace("/v1", "/empty"), "qwen_tokenplan")
    models, errors = bench.fetch_models(refresh=True)
    assert errors.get("qwen_tokenplan") == "Modell-Liste leer: die API hat keine Modelle geliefert"
    assert [m for m in models if m["provider"] == "qwen_tokenplan"] == []
    bench.save_config("sk-sp-test", base, "qwen_tokenplan")
    models, errors = bench.fetch_models(refresh=True)
    assert errors == {}
    print("PASS leere-modell-liste")

    bench.MODELS_CACHE.write_text(json.dumps({"fetched": bench.now_iso(), "models": [{"id": "legacy/model", "price_per_mtok": 1.0, "price_completion_per_mtok": 2.0}]}), encoding="utf-8")
    assert bench.model_pricing("legacy/model") is None
    assert bench.cached_catalog() == []
    bench.fetch_models(refresh=True)
    assert bench.model_pricing("deepseek-flash", "deepseek") == {"prompt": 0.3, "completion": 1.2}
    print("PASS cache-version-invalidierung")

    credits = bench.fetch_provider_credits("deepseek")
    assert credits["supported"] is True
    assert credits["is_available"] is True
    assert credits["balances"] == [{"currency": "CNY", "total": 110.0, "granted": 10.0, "topped_up": 100.0}]
    assert bench.fetch_provider_credits("minimax") == {"supported": False}
    assert bench.fetch_provider_credits("qwen_tokenplan") == {"supported": False}
    assert bench.fetch_provider_credits("glm") == {"supported": False}
    kimi_credits = bench.fetch_provider_credits("kimi")
    assert kimi_credits["supported"] is True
    assert kimi_credits["is_available"] is True
    assert kimi_credits["balances"] == [{"currency": "USD", "total": 49.5, "voucher": 46.5, "cash": 3.0}]
    assert bench.fetch_credits() == {"supported": False}
    print("PASS guthaben-pro-provider")

    payload = bench.config_payload(bench.load_config())
    assert payload["has_key"] is True
    assert [p["id"] for p in payload["providers"]] == bench.PROVIDER_ORDER
    assert all(p["has_key"] for p in payload["providers"])
    assert "…" in payload["providers"][0]["masked"]
    assert payload["providers"][1]["key_url"].startswith("https://")
    print("PASS config-payload")

    assert bench.provider_label("deepseek", "https://api.deepseek.com/v1") == "DeepSeek"
    assert bench.provider_label("openrouter", "https://openrouter.ai/api/v1") == "OpenRouter"
    assert bench.provider_label("openrouter", "http://localhost:11434/v1") is None
    assert bench.parse_model_spec("deepseek::deepseek-flash", "openrouter") == ("deepseek", "deepseek-flash")
    assert bench.parse_model_spec("gpt-4o", "openrouter") == ("openrouter", "gpt-4o")
    print("PASS label-und-cli-spec")

    tool_provider = bench.OpenAIProvider("agent-tool-model", base, "sk-or-test", 0.2, 10, provider_id="openrouter")
    tools = [{"type": "function", "function": {"name": "write_file", "description": "write", "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "content": {"type": "string"}}, "required": ["path", "content"]}}}]
    first = tool_provider.chat([{"role": "user", "content": "go"}], tools=tools)
    assert first["message"]["tool_calls"][0]["function"]["name"] == "write_file"
    assert first["content"] == ""
    assert TOOL_CALLS[0]["tool_choice"] == "auto"
    assert TOOL_CALLS[0]["tools"] == tools
    messages = [{"role": "user", "content": "go"}, dict(first["message"]), {"role": "tool", "tool_call_id": "call_1", "content": "{\"ok\": true}"}]
    second = tool_provider.chat(messages, tools=tools)
    assert second["message"].get("tool_calls") in (None, [])
    assert "json" in second["content"]
    assert second["tokens"]["total"] == 78
    print("PASS chat-tool-calls")

    from tasks import TASKS
    agent_tasks = {t["id"]: t for t in TASKS if t.get("lang") == "agents"}
    assert set(agent_tasks) == {"a_files", "a_records", "a_booking"}
    context_tasks = {t["id"]: t for t in TASKS if t.get("lang") == "context"}
    assert set(context_tasks) == {"c_needle", "c_crossref", "c_statetrack"}
    selected = bench.select_tasks("a_files,c_needle")
    assert {t["id"] for t in selected} == {"a_files", "c_needle"}
    print("PASS neue-task-ids")

    env = bench.AgentEnv(agent_tasks["a_files"]["agent_env"])
    assert env.execute("write_file", {"path": "/neu.txt", "content": "hallo"}) == {"ok": True, "path": "/neu.txt"}
    assert env.execute("read_file", {"path": "/neu.txt"})["content"] == "hallo"
    assert "error" in env.execute("read_file", {"path": "/fehlt.txt"})
    assert env.invalid_calls == 0
    assert "error" in env.execute("gibtsnicht", {})
    assert "error" in env.execute("write_file", {"path": "/x.txt"})
    assert "error" in env.execute("write_file", "kein json")
    assert env.invalid_calls == 3
    env.reset()
    assert env.invalid_calls == 0 and "/neu.txt" not in env.files
    print("PASS agent-env")

    refs = json.loads((bench.ROOT / "checks" / "agents" / "reference_answers.json").read_text(encoding="utf-8"))

    class ReplayProvider:
        def __init__(self, task_id):
            self.pending = list(refs[task_id]["calls"])
            self.answer = refs[task_id]["answer"]
            self.model = "replay-" + task_id
            self.label = "Replay"

        def chat(self, messages, tools=None):
            assert tools, "Agent-Loop muss Tools senden"
            if self.pending:
                tool, args = self.pending.pop(0)
                message = {"role": "assistant", "content": None, "tool_calls": [{"id": f"call_{len(self.pending)}", "type": "function", "function": {"name": tool, "arguments": json.dumps(args)}}]}
                content = ""
            else:
                content = "```json\n" + json.dumps(self.answer) + "\n```"
                message = {"role": "assistant", "content": content}
            return {"content": content, "message": message, "tokens": {"prompt": 100, "completion": 20, "total": 120, "estimated": False}, "cost": {"usd": 0.001, "source": "api"}}

    for task_id, task in agent_tasks.items():
        result = bench.run_agent_task(ReplayProvider(task_id), task, max_corrections=0)
        assert result["quality"] == 100 and result["success"], (task_id, result["errors"])
        assert result["static_quality"] == 100
        assert result["agent"]["invalid_calls"] == 0
        assert result["lang"] == "agents"
        assert result["tokens"]["total"] == 120 * (len(refs[task_id]["calls"]) + 1)
    print("PASS agent-tasks-replay")

    context_refs = json.loads((bench.ROOT / "checks" / "context" / "reference_answers.json").read_text(encoding="utf-8"))

    class ContextProvider:
        def __init__(self, ref):
            self.ref = ref
            self.model = "context-replay"
            self.label = "Replay"

        def chat(self, messages, tools=None):
            assert tools is None
            content = "```json\n" + json.dumps(self.ref) + "\n```"
            return {"content": content, "message": {"role": "assistant", "content": content}, "tokens": {"prompt": 62000, "completion": 300, "total": 62300, "estimated": False}, "cost": {"usd": 0.1, "source": "api"}}

    for task_id, task in context_tasks.items():
        result = bench.run_code_task(ContextProvider(context_refs[task_id]), task, max_corrections=0)
        assert result["quality"] == 100 and result["success"], (task_id, result["errors"])
        assert result["static_quality"] == 100
        assert result["lang"] == "context"
    print("PASS context-tasks-replay")

    server.shutdown()
    print("Alle Provider-Tests bestanden.")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
