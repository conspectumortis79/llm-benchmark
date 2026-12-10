import argparse
import base64
import http.client
import importlib.util
import json
import math
import os
import random
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from tasks import DEMO_SOLUTIONS, OUTPUT_RULE, SYSTEM_PROMPT, TASKS

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
DATA_DIR = Path(os.environ.get("LLMBENCH_DATA_DIR", str(ROOT)))
RESULTS = DATA_DIR / "results"
SHOTS = Path(os.environ.get("LLMBENCH_SHOTS_DIR", str(WEB / "shots")))
CHECKER = ROOT / "checker.mjs"
STATIC_CHECKER = ROOT / "quality.mjs"
CONFIG = DATA_DIR / "config.json"
MODELS_CACHE = DATA_DIR / "models_cache.json"
MODELS_CACHE_VERSION = 2

CHECK_WEIGHTS = {"no_errors": 40, "has_content": 20, "animating": 40}
MAX_PARALLEL = 4
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"

PROVIDERS = {
    "openrouter": {
        "name": "OpenRouter",
        "base_url": DEFAULT_BASE_URL,
        "env_keys": ["OPENROUTER_API_KEY"],
        "key_url": "https://openrouter.ai/keys",
        "credits_path": "/credits",
    },
    "minimax": {
        "name": "MiniMax",
        "base_url": "https://api.minimax.io/v1",
        "chat_path": "/text/chatcompletion_v2",
        "env_keys": ["MINIMAX_API_KEY"],
        "key_url": "https://platform.minimax.io/user-center/basic-information/interface-key",
        "temperature_limits": {"min": 0.0, "max": 1.0, "min_exclusive": True},
        "model_defaults": {
            "MiniMax-M4": {"context": 1000000, "prompt": 0.8, "completion": 3.1},
            "MiniMax-M3.1-Flash": {"context": 1000000, "prompt": 0.15, "completion": 0.6},
            "MiniMax-M3": {"context": 1000000, "prompt": 0.3, "completion": 1.2},
        },
    },
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "env_keys": ["DEEPSEEK_API_KEY"],
        "key_url": "https://platform.deepseek.com/api_keys",
        "credits_path": "/user/balance",
        "temperature_limits": {"min": 0.0, "max": 2.0},
        "model_defaults": {
            "deepseek-flash": {"context": 1000000, "prompt": 0.3, "completion": 1.2},
            "deepseek-v4-pro": {"context": 1000000, "prompt": 1.32, "completion": 3.96},
        },
    },
    "qwen_tokenplan": {
        "name": "Alibaba Cloud",
        "base_url": "https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1",
        "env_keys": ["TOKEN_PLAN_API_KEY", "QWEN_TOKEN_PLAN_API_KEY"],
        "key_url": "https://modelstudio.console.alibabacloud.com/ap-southeast-1/subscription/token-plan/personal",
        "key_prefix": "sk-sp-",
        "temperature_limits": {"min": 0.0, "max": 2.0, "max_exclusive": True},
    },
    "glm": {
        "name": "Z.ai",
        "base_url": "https://api.z.ai/api/paas/v4",
        "env_keys": ["GLM_API_KEY", "ZAI_API_KEY"],
        "key_url": "https://z.ai/manage-apikey/apikey-list",
        "temperature_limits": {"min": 0.0, "max": 1.0},
        "static_catalog": True,
        "model_defaults": {
            "glm-5.4": {"context": 1000000, "prompt": 1.4, "completion": 4.4},
            "glm-5.3": {"context": 1000000, "prompt": 1.4, "completion": 4.4},
            "glm-5.3-flash": {"context": 1000000, "prompt": 0.15, "completion": 0.5},
            "glm-5.3-flashx": {"context": 1000000, "prompt": 0.37, "completion": 1.25},
            "glm-5.2": {"context": 1000000, "prompt": 1.4, "completion": 4.4},
        },
    },
    "kimi": {
        "name": "Moonshot AI",
        "base_url": "https://api.moonshot.ai/v1",
        "env_keys": ["KIMI_API_KEY", "MOONSHOT_API_KEY"],
        "key_url": "https://platform.kimi.ai/console/api-keys",
        "credits_path": "/users/me/balance",
        "omit_temperature": True,
        "model_defaults": {
            "kimi-k3.1-pro": {"context": 1048576, "prompt": 2.0, "completion": 10.0},
            "kimi-k3.1-pro-highspeed": {"context": 1048576, "prompt": 4.0, "completion": 20.0},
            "kimi-k3": {"context": 1048576, "prompt": 3.0, "completion": 15.0},
            "kimi-k2.7-code": {"context": 262144, "prompt": 0.95, "completion": 4.0},
            "kimi-k2.7-code-highspeed": {"context": 262144, "prompt": 1.9, "completion": 8.0},
            "kimi-k2.6": {"context": 262144, "prompt": 0.95, "completion": 4.0},
        },
    },
}
PROVIDER_ORDER = list(PROVIDERS)

DEMO_PROFILES = [
    {"model": "demo-fast-coder", "latency": 0.35, "jitter": 0.1, "wrong": [0, 0, 1, 0, 0, 0], "price": {"prompt": 0.5, "completion": 1.5}},
    {"model": "demo-slow-thinker", "latency": 0.95, "jitter": 0.2, "wrong": [1, 1, 0, 2, 99, 2], "price": {"prompt": 3.0, "completion": 15.0}},
]

DATA_LOCK = threading.Lock()
JOB_LOCK = threading.Lock()
JOB = None
CANCEL_EVENT = None
CURRENT_PROVIDERS = {}
PROC_LOCK = threading.Lock()
ACTIVE_PROCS = []
SERVER_INFO = None


class CancelledError(Exception):
    pass


def check_cancel():
    if CANCEL_EVENT is not None and CANCEL_EVENT.is_set():
        raise CancelledError()


def check_task_timeout(provider):
    ev = getattr(provider, "_timeout_event", None)
    if ev is not None and ev.is_set():
        raise RuntimeError("Task-Timeout abgelaufen")


def kill_process_group(proc):
    try:
        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        pass


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def slug(text):
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", text).strip("-").lower()[:60]


def read_stored_config():
    if CONFIG.exists():
        try:
            data = json.loads(CONFIG.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def env_api_key(spec):
    for name in spec["env_keys"]:
        value = os.environ.get(name)
        if value:
            return value
    return ""


def provider_config(stored, provider_id):
    spec = PROVIDERS[provider_id]
    entry = (stored.get("providers") or {}).get(provider_id) or {}
    legacy_key = stored.get("api_key") if provider_id == "openrouter" else None
    legacy_base = stored.get("base_url") if provider_id == "openrouter" else None
    api_key = entry.get("api_key") or legacy_key or env_api_key(spec)
    base_url = entry.get("base_url") or legacy_base
    if not base_url and provider_id == "openrouter":
        base_url = os.environ.get("OPENROUTER_BASE_URL")
    return {
        "id": provider_id,
        "name": spec["name"],
        "api_key": api_key,
        "base_url": base_url or spec["base_url"],
        "from_file": bool(entry.get("api_key") or legacy_key),
        "base_url_from_file": bool(entry.get("base_url") or legacy_base),
        "key_url": spec["key_url"],
    }


def load_config():
    stored = read_stored_config()
    providers = {pid: provider_config(stored, pid) for pid in PROVIDER_ORDER}
    openrouter = providers["openrouter"]
    return {
        "api_key": openrouter["api_key"],
        "base_url": openrouter["base_url"],
        "from_file": openrouter["from_file"],
        "base_url_from_file": openrouter["base_url_from_file"],
        "providers": providers,
        "has_any_key": any(p["api_key"] for p in providers.values()),
    }


def save_config(api_key=None, base_url=None, provider="openrouter"):
    if provider not in PROVIDERS:
        raise RuntimeError(f"Unbekannter Anbieter: {provider}")
    stored = read_stored_config()
    if provider == "openrouter":
        if api_key is not None:
            stored["api_key"] = api_key
        if base_url is not None:
            stored["base_url"] = base_url
    else:
        entry = stored.setdefault("providers", {}).setdefault(provider, {})
        if api_key is not None:
            entry["api_key"] = api_key
        if base_url is not None:
            entry["base_url"] = base_url
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(stored, indent=2) + "\n", encoding="utf-8")
    CONFIG.chmod(0o600)
    return stored


def mask_key(key):
    if not key:
        return "(nicht gesetzt)"
    return key[:10] + "…" + key[-4:] if len(key) > 18 else "…"


def config_payload(cfg):
    return {
        "has_key": cfg["has_any_key"],
        "base_url": cfg["base_url"],
        "masked": mask_key(cfg["api_key"]),
        "providers": [
            {
                "id": pid,
                "name": cfg["providers"][pid]["name"],
                "has_key": bool(cfg["providers"][pid]["api_key"]),
                "masked": mask_key(cfg["providers"][pid]["api_key"]) if cfg["providers"][pid]["api_key"] else "",
                "base_url": cfg["providers"][pid]["base_url"],
                "key_url": cfg["providers"][pid]["key_url"],
                "credits": bool(PROVIDERS[pid].get("credits_path")),
            }
            for pid in PROVIDER_ORDER
        ],
    }


def provider_label(provider_id, base_url):
    if provider_id == "openrouter" and "openrouter.ai" not in base_url:
        return None
    return PROVIDERS[provider_id]["name"]


def temperature_range_text(limits):
    low = "(" if limits.get("min_exclusive") else "["
    high = ")" if limits.get("max_exclusive") else "]"
    return f"{low}{limits['min']:g}, {limits['max']:g}{high}"


def validate_temperature(provider_id, temperature):
    if not math.isfinite(temperature):
        raise RuntimeError("Temperatur muss eine endliche Zahl sein")
    limits = PROVIDERS.get(provider_id, {}).get("temperature_limits")
    if not limits:
        return
    low = limits["min"]
    high = limits["max"]
    below = temperature < low or (limits.get("min_exclusive") and temperature <= low)
    above = temperature > high or (limits.get("max_exclusive") and temperature >= high)
    if below or above:
        raise RuntimeError(
            f"Temperatur {temperature:g} ist für {PROVIDERS[provider_id]['name']} ungültig. "
            f"Erlaubt: {temperature_range_text(limits)}"
        )


def validate_provider_key(provider_id, api_key):
    spec = PROVIDERS.get(provider_id, {})
    prefix = spec.get("key_prefix")
    if prefix and api_key and not api_key.startswith(prefix):
        raise RuntimeError(f"API-Key für {spec['name']} muss mit {prefix} beginnen")


def ssl_context():
    context = ssl.create_default_context()
    if context.cert_store_stats()["x509_ca"] == 0:
        for candidate in ("/etc/ssl/cert.pem", "/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt"):
            if Path(candidate).exists():
                context.load_verify_locations(cafile=candidate)
                break
    return context


def extract_html(content):
    pairs = re.findall(r"```([\w+-]*)[ \t]*\r?\n(.*?)```", content, re.S)
    html_blocks = [body for lang, body in pairs if lang.lower() in ("html", "htm")]
    if html_blocks:
        return max(html_blocks, key=len).strip()
    doc_blocks = [body for _, body in pairs if "<html" in body.lower() or "<!doctype" in body.lower()]
    if doc_blocks:
        return max(doc_blocks, key=len).strip()
    lowered = content.lower()
    if "<html" in lowered:
        start = lowered.find("<!doctype")
        if start < 0:
            start = lowered.find("<html")
        end = lowered.rfind("</html>")
        if end > start:
            return content[start:end + 7].strip()
    css = [body for lang, body in pairs if lang.lower() == "css"]
    js = [body for lang, body in pairs if lang.lower() in ("js", "javascript")]
    if css or js:
        return (
            "<!DOCTYPE html><html><head><meta charset=\"utf-8\"><style>"
            + "\n".join(css)
            + "</style></head><body><script>"
            + "\n".join(js)
            + "</script></body></html>"
        )
    return None


def estimate_tokens(text):
    return max(1, len(text) // 4)


def load_models_cache():
    if not MODELS_CACHE.exists():
        return {}
    try:
        cache = json.loads(MODELS_CACHE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    if not isinstance(cache, dict) or cache.get("version") != MODELS_CACHE_VERSION:
        return {}
    return cache


def with_provider(models, provider_id):
    tagged = []
    for model in models:
        entry = dict(model)
        entry["provider"] = provider_id
        entry["provider_name"] = PROVIDERS[provider_id]["name"]
        tagged.append(entry)
    return tagged


def cached_catalog():
    sections = load_models_cache().get("providers") or {}
    merged = []
    for pid in PROVIDER_ORDER:
        merged.extend(with_provider(sections.get(pid, {}).get("models", []), pid))
    return merged


def model_pricing(model_id, provider_id=None):
    sections = load_models_cache().get("providers") or {}
    if provider_id is not None:
        order = [provider_id] if provider_id in sections else []
    else:
        order = [pid for pid in PROVIDER_ORDER if pid in sections] + [pid for pid in sections if pid not in PROVIDER_ORDER]
    for pid in order:
        for entry in sections.get(pid, {}).get("models", []):
            if entry.get("id") != model_id:
                continue
            if "price_per_mtok" not in entry or "price_completion_per_mtok" not in entry:
                return None
            return {"prompt": entry["price_per_mtok"], "completion": entry["price_completion_per_mtok"]}
    return None


def cost_from_pricing(model_id, prompt_tokens, completion_tokens, provider_id=None):
    pricing = model_pricing(model_id, provider_id)
    if not pricing:
        return None
    return (prompt_tokens * pricing["prompt"] + completion_tokens * pricing["completion"]) / 1_000_000


class OpenAIProvider:
    def __init__(self, model, base_url, api_key, temperature, timeout, provider_id="openrouter", label=None, chat_path=None):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.temperature = temperature
        self.timeout = timeout
        self.provider_id = provider_id
        self.label = label or urlparse(self.base_url).netloc or self.base_url
        self.chat_path = chat_path or PROVIDERS.get(provider_id, {}).get("chat_path") or "/chat/completions"
        parsed = urlparse(self.base_url)
        self._scheme = parsed.scheme
        self._host = parsed.hostname
        self._port = parsed.port or (443 if parsed.scheme == "https" else 80)
        self._prefix = parsed.path.rstrip("/")
        self._conn = None
        self.aborted = False
        self._ssl_context = ssl_context() if self._scheme == "https" else None

    def abort(self):
        self.aborted = True
        conn = self._conn
        self._conn = None
        if conn is not None:
            try:
                if conn.sock is not None:
                    conn.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                conn.close()
            except OSError:
                pass

    def _connection(self):
        if self._conn is None:
            cls = http.client.HTTPSConnection if self._scheme == "https" else http.client.HTTPConnection
            self._conn = cls(self._host, self._port, timeout=self.timeout, context=self._ssl_context) if self._scheme == "https" else cls(self._host, self._port, timeout=self.timeout)
        return self._conn

    def _request(self, method, path, body=None):
        if self.aborted:
            raise RuntimeError("Abgebrochen")
        headers = {}
        if self.api_key:
            headers["Authorization"] = "Bearer " + self.api_key
        if "openrouter.ai" in self.base_url:
            headers["HTTP-Referer"] = "http://127.0.0.1:8790"
            headers["X-Title"] = "LLM Benchmark"
        if body is not None:
            headers["Content-Type"] = "application/json"
        last_err = None
        for _ in range(2):
            conn = self._connection()
            try:
                conn.request(method, self._prefix + path, body=body, headers=headers)
                response = conn.getresponse()
                raw = response.read()
                status = response.status
                if response.will_close:
                    self._conn = None
                return status, raw
            except (http.client.HTTPException, OSError) as err:
                last_err = err
                try:
                    conn.close()
                except OSError:
                    pass
                self._conn = None
                if self.aborted:
                    raise RuntimeError("Abgebrochen")
        raise RuntimeError(f"API nicht erreichbar: {last_err}")

    def chat(self, messages, tools=None):
        payload = {"model": self.model, "messages": messages}
        if not PROVIDERS.get(self.provider_id, {}).get("omit_temperature"):
            payload["temperature"] = self.temperature
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        status, raw = self._request("POST", self.chat_path, json.dumps(payload).encode("utf-8"))
        if status >= 400:
            body = raw.decode("utf-8", errors="replace")[:800]
            raise RuntimeError(f"API HTTP {status}: {body}")
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as err:
            raise RuntimeError(f"Unerwartetes API-Antwortformat: {raw[:500]!r}") from err
        base_resp = data.get("base_resp")
        if isinstance(base_resp, dict) and base_resp.get("status_code") not in (None, 0):
            raise RuntimeError(f"API Fehler {base_resp.get('status_code')}: {base_resp.get('status_msg') or 'unbekannt'}")
        try:
            choice = data["choices"][0]
            message = choice["message"]
            content = message.get("content")
        except (KeyError, IndexError, TypeError) as err:
            raise RuntimeError(f"Unerwartetes API-Antwortformat: {json.dumps(data)[:500]}") from err
        if choice.get("finish_reason") == "length":
            raise RuntimeError("Antwort abgeschnitten (finish_reason=length): Ausgabelimit des Anbieters erreicht")
        if not isinstance(content, str):
            content = "" if content is None else str(content)
        usage = data.get("usage") or {}
        prompt_tokens = usage.get("prompt_tokens")
        completion_tokens = usage.get("completion_tokens")
        estimated = prompt_tokens is None or completion_tokens is None
        if estimated:
            prompt_tokens = sum(estimate_tokens(m.get("content") or "") for m in messages)
            completion_tokens = estimate_tokens(content)
        cost = usage.get("cost")
        cost_source = "api" if isinstance(cost, (int, float)) else None
        if cost_source is None and "openrouter.ai" in self.base_url and data.get("id"):
            cost, cost_source = self.fetch_generation_cost(data["id"])
        if cost_source is None:
            cost = cost_from_pricing(self.model, prompt_tokens, completion_tokens, self.provider_id)
            if cost is not None:
                cost_source = "estimated"
        return {
            "content": content,
            "message": message,
            "tokens": {
                "prompt": prompt_tokens,
                "completion": completion_tokens,
                "total": usage.get("total_tokens") or prompt_tokens + completion_tokens,
                "estimated": estimated,
            },
            "cost": {"usd": float(cost) if cost is not None else None, "source": cost_source},
        }

    def fetch_generation_cost(self, generation_id):
        try:
            status, raw = self._request("GET", "/generation?id=" + urllib.parse.quote(str(generation_id)))
            if status >= 400:
                return None, None
            payload = json.loads(raw.decode("utf-8"))
            total = (payload.get("data") or {}).get("total_cost")
            if isinstance(total, (int, float)):
                return float(total), "generation"
        except (RuntimeError, ValueError):
            pass
        return None, None


class DemoProvider:
    def __init__(self, profile):
        self.profile = profile
        self.model = profile["model"]
        self.label = "demo"

    def chat(self, messages):
        first_user = next(m["content"] for m in messages if m["role"] == "user")
        task_index = next(i for i, t in enumerate(TASKS) if t["prompt"] in first_user)
        attempt = sum(1 for m in messages if m["role"] == "assistant")
        time.sleep(max(0.05, self.profile["latency"] + random.uniform(-self.profile["jitter"], self.profile["jitter"])))
        solution = DEMO_SOLUTIONS[TASKS[task_index]["id"]]
        if attempt < self.profile["wrong"][task_index]:
            if (task_index + attempt) % 2 == 0:
                content = solution.replace("<script>", "<script>\nmissingBootstrap();", 1)
            else:
                content = solution.replace("frame(0);", "", 1)
        else:
            content = solution
        wrapped = "```html\n" + content + "\n```"
        prompt_tokens = sum(estimate_tokens(m["content"]) for m in messages)
        completion_tokens = estimate_tokens(wrapped)
        price = self.profile["price"]
        cost = (prompt_tokens * price["prompt"] + completion_tokens * price["completion"]) / 1_000_000
        return {
            "content": wrapped,
            "tokens": {
                "prompt": prompt_tokens,
                "completion": completion_tokens,
                "total": prompt_tokens + completion_tokens,
                "estimated": True,
            },
            "cost": {"usd": cost, "source": "estimated"},
        }


def run_tool_process(command, timeout_s, poll_s, timeout_label):
    started = time.perf_counter()
    try:
        proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    except OSError as err:
        return None, str(err), time.perf_counter() - started
    with PROC_LOCK:
        ACTIVE_PROCS.append(proc)
    try:
        deadline = started + timeout_s
        while proc.poll() is None:
            if CANCEL_EVENT is not None and CANCEL_EVENT.is_set():
                kill_process_group(proc)
                return None, "Abgebrochen", time.perf_counter() - started
            if time.perf_counter() > deadline:
                kill_process_group(proc)
                return None, f"{timeout_label} nach {timeout_s}s", time.perf_counter() - started
            time.sleep(poll_s)
        stdout, stderr = proc.communicate()
    finally:
        with PROC_LOCK:
            if proc in ACTIVE_PROCS:
                ACTIVE_PROCS.remove(proc)
    report = None
    lines = [line for line in stdout.splitlines() if line.strip()]
    if lines:
        try:
            parsed = json.loads(lines[-1])
            report = parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            report = None
    return report, stderr, time.perf_counter() - started


def run_checker(html_path, shot_prefix, quick):
    command = ["node", str(CHECKER), str(html_path), str(shot_prefix)]
    if quick:
        command.append("--quick")
    report, stderr, duration = run_tool_process(command, 110, 0.2, "Browser-Check Timeout")
    if report is None or not report.get("ok"):
        detail = (report or {}).get("error") or stderr[-400:] or "Checker ohne Ergebnis"
        return dict(empty_checker_report(), errors=[str(detail)], duration_s=duration)
    if not report.get("a11y"):
        report["a11y"] = empty_a11y()
    if not report.get("performance"):
        report["performance"] = empty_performance()
    report["duration_s"] = duration
    return report


def run_static_check(html_path):
    command = ["node", str(STATIC_CHECKER), str(html_path)]
    nice = shutil.which("nice")
    if nice:
        command = [nice, "-n", "10"] + command
    report, stderr, duration = run_tool_process(command, 60, 0.1, "Statik-Check Timeout")
    if report is None:
        return {"ok": False, "error": stderr[-400:] or "Statik-Checker ohne Ergebnis", "duration_s": duration}
    report["duration_s"] = duration
    return report


PY_CHECKS = ROOT / "checks" / "python"
PHP_CHECKS = ROOT / "checks" / "php"
REASONING_CHECKS = ROOT / "checks" / "reasoning"
TEXTING_CHECKS = ROOT / "checks" / "texting"
CONTEXT_CHECKS = ROOT / "checks" / "context"
AGENTS_CHECKS = ROOT / "checks" / "agents"

_env_spec = importlib.util.spec_from_file_location("agent_environment", AGENTS_CHECKS / "environment.py")
_env_module = importlib.util.module_from_spec(_env_spec)
_env_spec.loader.exec_module(_env_module)
AgentEnv = _env_module.AgentEnv
CODE_SYSTEM_PROMPT = "You are an expert software engineer specializing in clean, correct, idiomatic code. Follow the specification exactly."


def code_output_rule(lang):
    if lang in ("reasoning", "texting", "context"):
        return (
            "\n\nRequirements: Reply with exactly one JSON object in a single ```json code block, shaped "
            '{"steps": [{"metric": name, "value": number}], "answer": {...}} exactly as the task specifies. '
            "No explanations outside the code block, no comments inside the JSON."
        )
    fence = "php" if lang == "php" else "python"
    return (
        f"\n\nRequirements: Reply with exactly one complete {lang} file in a single ```{fence} code block. "
        "No explanations outside the code block."
    )


def extract_fenced(content, fence):
    match = re.search(r"```" + fence + r"\s*\n(.*?)```", content or "", re.S)
    return match.group(1) if match else None


def run_json_check(checks_dir, label, candidate_path, task):
    command = [sys.executable, str(checks_dir / "verify.py"), task["id"], str(candidate_path)]
    report, stderr, duration = run_tool_process(command, 60, 0.1, label + "-Check Timeout")
    if report is None:
        return {"passed": 0, "total": 1, "failures": ["checker"], "errors": [stderr[-400:] or label + "-Checker ohne Ergebnis"], "process_passed": 0, "process_total": 1, "duration_s": duration}
    report["duration_s"] = duration
    return report


def run_script_check(checks_dir, ext, interpreter, candidate_path, task, phase, timeout_s, label):
    debug = bool(task.get("bugs"))
    kind = "refactor" if task.get("solid") else ("debug" if debug else "sheet")
    harness = checks_dir / f"test_{ext}_{kind}.{ext}"
    command = interpreter + [str(harness), str(candidate_path)]
    if not debug and not task.get("solid"):
        command.append(str(phase))
    report, stderr, duration = run_tool_process(command, timeout_s, 0.1, label + "-Check Timeout")
    if report is None:
        return {"passed": 0, "total": 0, "failures": [], "errors": [stderr[-400:] or label + "-Checker ohne Ergebnis"], "duration_s": duration}
    report["duration_s"] = duration
    return report


def run_python_check(candidate_path, task, phase):
    return run_script_check(PY_CHECKS, "py", [sys.executable], candidate_path, task, phase, 60, "Python")


def run_php_check(candidate_path, task, phase):
    return run_script_check(PHP_CHECKS, "php", ["php"], candidate_path, task, phase, 120, "PHP")


def run_script_static(checks_dir, ext, interpreter, candidate_path, label):
    command = interpreter + [str(checks_dir / f"static_{ext}.{ext}"), str(candidate_path)]
    report, stderr, duration = run_tool_process(command, 60, 0.1, label + "-Statik Timeout")
    if report is None:
        return {"ok": False, "error": stderr[-400:] or label + "-Statik ohne Ergebnis", "duration_s": duration}
    report["duration_s"] = duration
    return report


def run_python_static(candidate_path):
    return run_script_static(PY_CHECKS, "py", [sys.executable], candidate_path, "Python")


def run_php_static(candidate_path):
    return run_script_static(PHP_CHECKS, "php", ["php"], candidate_path, "PHP")


def build_python_feedback(report, label, lang="python"):
    problems = [f"Die Hidden-Tests ({label}) sind nicht vollständig bestanden: {report.get('passed', 0)}/{report.get('total', 0)}."]
    failed = report.get("failures") or []
    if failed:
        problems.append("Fehlgeschlagene Tests: " + ", ".join(failed))
    for error in (report.get("errors") or [])[:3]:
        problems.append("Fehler: " + error.strip().splitlines()[-1])
    return (
        "\n".join(problems)
        + f"\n\nAntworte mit dem vollständigen, korrigierten {'JSON' if lang in ('reasoning', 'texting', 'context', 'agents') else lang}-Code in einem einzigen ```{'json' if lang in ('reasoning', 'texting', 'context', 'agents') else lang} Codeblock. "
        "Keine Erklärungen außerhalb des Codeblocks."
    )


def summarize_attempts(attempts, corrections):
    total_tokens = {
        "prompt": sum(a["tokens"]["prompt"] for a in attempts),
        "completion": sum(a["tokens"]["completion"] for a in attempts),
        "total": sum(a["tokens"]["total"] for a in attempts),
        "estimated": any(a["tokens"]["estimated"] for a in attempts),
    }
    api_time = sum(a["api_s"] for a in attempts)
    check_time = sum(a["check_s"] for a in attempts)
    static_time = sum(a["static_s"] for a in attempts)
    last_attempt = attempts[-1]
    final_quality = last_attempt["quality"]
    final_static_quality = last_attempt.get("static_quality")
    initial_static_quality = attempts[0].get("static_quality")
    static_gain = None
    if isinstance(final_static_quality, (int, float)) and isinstance(initial_static_quality, (int, float)):
        static_gain = final_static_quality - initial_static_quality
    cost_values = [a["cost"]["usd"] for a in attempts]
    cost_complete = all(v is not None for v in cost_values)
    success = final_quality == 100
    return {
        "quality": final_quality,
        "success": success,
        "corrections": corrections,
        "first_try": success and corrections == 0,
        "tokens": total_tokens,
        "cost": {"usd": sum(cost_values) if cost_complete else None, "estimated": any(a["cost"]["source"] == "estimated" for a in attempts)},
        "duration_s": round(api_time + check_time + static_time, 2),
        "api_time_s": round(api_time, 2),
        "static_time_s": round(static_time, 2),
        "tokens_per_s": round(total_tokens["completion"] / api_time, 1) if api_time > 0 else 0,
        "static_quality": final_static_quality,
        "initial_static_quality": initial_static_quality,
        "static_gain": static_gain,
    }


def run_code_task(provider, task, max_corrections, tag="", progress=None):
    lang = task.get("lang") or "python"
    text_lang = lang in ("reasoning", "texting", "context")
    fence = "json" if text_lang else lang
    run_check = run_php_check if lang == "php" else run_python_check
    run_static = run_php_static if lang == "php" else run_python_static
    suffix = {"python": ".py", "php": ".php", "reasoning": ".json", "texting": ".json", "context": ".json"}[lang]
    code_rule = code_output_rule(lang)
    phases = task.get("phases") or [{"prompt": task["prompt"]}]
    messages = [
        {"role": "system", "content": CODE_SYSTEM_PROMPT},
        {"role": "user", "content": phases[0]["prompt"] + code_rule},
    ]
    attempts = []
    corrections = 0
    last_report = {"passed": 0, "total": 0, "failures": [], "errors": []}
    for phase_index, phase in enumerate(phases):
        if phase_index > 0:
            messages.append({"role": "user", "content": phase["prompt"]})
        for attempt_index in range(max_corrections + 1):
            check_cancel()
            check_task_timeout(provider)
            api_started = time.perf_counter()
            response = provider.chat(messages)
            api_seconds = time.perf_counter() - api_started
            check_cancel()
            check_task_timeout(provider)
            code = extract_fenced(response["content"], fence)
            static_report = None
            if code is None:
                report = {"passed": 0, "total": 1, "failures": ["code_missing"], "errors": [f"Kein {lang}-Code in der Antwort gefunden"], "duration_s": 0}
            else:
                tmp_dir = Path(tempfile.mkdtemp(prefix="llmbench-code-"))
                candidate = tmp_dir / ("candidate" + suffix)
                candidate.write_text(code, encoding="utf-8")
                try:
                    if text_lang:
                        checks_dir = {"reasoning": REASONING_CHECKS, "texting": TEXTING_CHECKS, "context": CONTEXT_CHECKS}[lang]
                        report = run_json_check(checks_dir, lang.capitalize(), candidate, task)
                    else:
                        report = run_check(candidate, task, phase_index + 1)
                    if text_lang:
                        pt = report.get("process_total") or 1
                        process = round(100 * (report.get("process_passed") or 0) / pt)
                        static_report = {"ok": True, "sloc": 0, "scores": {"static": process}, "totals": {"errors": len(report.get("failures") or []), "warnings": 0}, "density": {}, "complexity": {}, "duplication": {}, "messages": [], "duration_s": report.get("duration_s", 0)}
                    else:
                        static_report = run_static(candidate)
                    if task.get("solid") and static_report.get("ok") and isinstance((static_report.get("scores") or {}).get("solid"), (int, float)):
                        scores = static_report["scores"]
                        scores["static"] = round((scores["static"] + scores["solid"]) / 2)
                finally:
                    shutil.rmtree(tmp_dir, ignore_errors=True)
            check_cancel()
            total = report.get("total") or 0
            score = round(100 * report.get("passed", 0) / total) if total else 0
            code_score = static_quality(static_report)
            attempts.append({
                "index": attempt_index,
                "phase": phase_index + 1,
                "kind": "initial" if attempt_index == 0 else "korrektur",
                "tokens": response["tokens"],
                "cost": response.get("cost") or {"usd": None, "source": None},
                "api_s": round(api_seconds, 2),
                "check_s": round(report.get("duration_s", 0), 2),
                "static_s": round((static_report or {}).get("duration_s", 0), 2),
                "checks": {
                    "tests_passed": report.get("passed", 0),
                    "tests_total": total,
                    "no_errors": score == 100,
                    "has_content": code is not None,
                },
                "quality": score,
                "fps": 0,
                "diff_ratio": None,
                "distinct_colors": None,
                "load_ms": None,
                "a11y": empty_a11y(),
                "performance": empty_performance(),
                "static_quality": code_score,
                "static": static_report,
                "errors": (report.get("failures") or []) + (report.get("errors") or []),
                "warnings": [m["message"] for m in (static_report or {}).get("messages", []) if m.get("severity") == "warning"][:12],
                "code": code or "",
            })
            messages.append({"role": "assistant", "content": response["content"]})
            label = f"Phase {phase_index + 1} · " + ("Initial" if attempt_index == 0 else f"Korrektur {attempt_index}")
            print(f"  {tag}{task['title']} · {label}: Tests {report.get('passed', 0)}/{total} · Code {code_score}%", flush=True)
            if progress:
                progress({"phase": "attempt", "task": task["title"], "attempt": label, "quality": score, "code_quality": code_score})
            last_report = report
            if score == 100:
                break
            if attempt_index == max_corrections:
                break
            corrections += 1
            messages.append({"role": "user", "content": build_python_feedback(report, label, lang)})
    summary = summarize_attempts(attempts, corrections)
    last_attempt = attempts[-1]
    debug = None
    if task.get("bugs"):
        debug = {"fixed": len(last_report.get("bugs_fixed") or []), "total": last_report.get("bugs_total") or len(task["bugs"])}
    return {
        "id": task["id"],
        "title": task["title"],
        "lang": lang,
        "solid_task": bool(task.get("solid")),
        **summary,
        "fps": 0,
        "checks": last_attempt["checks"],
        "tests": {"passed": last_report.get("passed", 0), "total": last_report.get("total") or 0},
        "debug": debug,
        "a11y": empty_a11y(),
        "performance": empty_performance(),
        "static": static_summary(last_attempt.get("static")),
        "errors": last_attempt.get("errors", []),
        "warnings": last_attempt.get("warnings", []),
        "attempts": attempts,
        "final_code": last_attempt["code"],
        "shots": {"a": None, "b": None},
    }


def run_agent_episode(provider, task, messages, env):
    tools = task["agent_tools"]
    max_rounds = task.get("max_rounds", 24)
    max_tool_calls = task.get("max_tool_calls", 60)
    tokens = {"prompt": 0, "completion": 0, "total": 0, "estimated": False}
    cost_sum = 0.0
    cost_complete = True
    cost_estimated = False
    api_seconds = 0.0
    rounds = 0
    final_content = None
    budget_exhausted = False
    while rounds < max_rounds:
        check_cancel()
        check_task_timeout(provider)
        api_started = time.perf_counter()
        response = provider.chat(messages, tools=tools)
        api_seconds += time.perf_counter() - api_started
        rounds += 1
        for key in ("prompt", "completion", "total"):
            tokens[key] += response["tokens"][key]
        tokens["estimated"] = tokens["estimated"] or response["tokens"]["estimated"]
        cost = response.get("cost") or {}
        if isinstance(cost.get("usd"), (int, float)):
            cost_sum += cost["usd"]
            cost_estimated = cost_estimated or cost.get("source") == "estimated"
        else:
            cost_complete = False
        message = response["message"]
        tool_calls = message.get("tool_calls") or []
        if not tool_calls:
            final_content = response["content"]
            break
        assistant_msg = dict(message)
        if assistant_msg.get("content") is None:
            assistant_msg["content"] = ""
        messages.append(assistant_msg)
        for call in tool_calls:
            check_cancel()
            check_task_timeout(provider)
            fn = call.get("function") or {}
            result = env.execute(fn.get("name"), fn.get("arguments"))
            messages.append({"role": "tool", "tool_call_id": call.get("id"), "content": json.dumps(result, ensure_ascii=False)})
        if len(env.calls) > max_tool_calls:
            budget_exhausted = True
            break
    else:
        budget_exhausted = True
    return {
        "tokens": tokens,
        "cost": {"usd": cost_sum if cost_complete else None, "source": ("estimated" if cost_estimated else "api") if cost_complete else None},
        "api_s": round(api_seconds, 2),
        "rounds": rounds,
        "final_content": final_content,
        "budget_exhausted": budget_exhausted,
    }


def run_agent_task(provider, task, max_corrections, tag="", progress=None):
    env = AgentEnv(task["agent_env"])
    messages = [
        {"role": "system", "content": CODE_SYSTEM_PROMPT},
        {"role": "user", "content": task["prompt"]},
    ]
    attempts = []
    corrections = 0
    last_report = {"passed": 0, "total": 0, "failures": [], "errors": []}
    for attempt_index in range(max_corrections + 1):
        check_cancel()
        check_task_timeout(provider)
        env.reset()
        episode = run_agent_episode(provider, task, messages, env)
        check_cancel()
        code = extract_fenced(episode["final_content"], "json") if episode["final_content"] else None
        steps = []
        answer = None
        if code:
            try:
                parsed = json.loads(code)
                if isinstance(parsed, dict):
                    steps = parsed.get("steps") or []
                    answer = parsed.get("answer")
            except ValueError:
                pass
        candidate_obj = {
            "state": env.snapshot(),
            "calls": env.calls,
            "invalid_calls": env.invalid_calls,
            "tool_calls": len(env.calls),
            "rounds": episode["rounds"],
            "final_answer_present": code is not None and answer is not None,
            "steps": steps,
            "answer": answer,
        }
        tmp_dir = Path(tempfile.mkdtemp(prefix="llmbench-agent-"))
        candidate = tmp_dir / "candidate.json"
        candidate.write_text(json.dumps(candidate_obj, ensure_ascii=False), encoding="utf-8")
        try:
            report = run_json_check(AGENTS_CHECKS, "Agents", candidate, task)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        if episode["budget_exhausted"]:
            report.setdefault("errors", []).append("Tool-Budget erschöpft: keine finale Antwort innerhalb des Runden-/Call-Limits")
        pt = report.get("process_total") or 1
        process = round(100 * (report.get("process_passed") or 0) / pt)
        static_report = {"ok": True, "sloc": 0, "scores": {"static": process}, "totals": {"errors": len(report.get("failures") or []), "warnings": 0}, "density": {}, "complexity": {}, "duplication": {}, "messages": [], "duration_s": report.get("duration_s", 0)}
        check_cancel()
        total = report.get("total") or 0
        score = round(100 * report.get("passed", 0) / total) if total else 0
        agent_stats = {"tool_calls": len(env.calls), "invalid_calls": env.invalid_calls, "rounds": episode["rounds"]}
        attempts.append({
            "index": attempt_index,
            "phase": 1,
            "kind": "initial" if attempt_index == 0 else "korrektur",
            "tokens": episode["tokens"],
            "cost": episode["cost"],
            "api_s": episode["api_s"],
            "check_s": round(report.get("duration_s", 0), 2),
            "static_s": 0,
            "checks": {
                "tests_passed": report.get("passed", 0),
                "tests_total": total,
                "no_errors": score == 100,
                "has_content": code is not None,
            },
            "quality": score,
            "fps": 0,
            "diff_ratio": None,
            "distinct_colors": None,
            "load_ms": None,
            "a11y": empty_a11y(),
            "performance": empty_performance(),
            "static_quality": process,
            "static": static_report,
            "errors": (report.get("failures") or []) + (report.get("errors") or []),
            "warnings": [],
            "code": code or "",
            "agent": agent_stats,
        })
        if episode["final_content"]:
            messages.append({"role": "assistant", "content": episode["final_content"]})
        label = "Initial" if attempt_index == 0 else f"Korrektur {attempt_index}"
        print(f"  {tag}{task['title']} · {label}: Tests {report.get('passed', 0)}/{total} · Prozess {process}% · Tool-Calls {len(env.calls)}", flush=True)
        if progress:
            progress({"phase": "attempt", "task": task["title"], "attempt": label, "quality": score, "code_quality": process})
        last_report = report
        if score == 100:
            break
        if attempt_index == max_corrections:
            break
        corrections += 1
        messages.append({"role": "user", "content": build_python_feedback(report, label, "agents")})
    summary = summarize_attempts(attempts, corrections)
    last_attempt = attempts[-1]
    return {
        "id": task["id"],
        "title": task["title"],
        "lang": "agents",
        "solid_task": False,
        **summary,
        "fps": 0,
        "checks": last_attempt["checks"],
        "tests": {"passed": last_report.get("passed", 0), "total": last_report.get("total") or 0},
        "debug": None,
        "agent": last_attempt["agent"],
        "a11y": empty_a11y(),
        "performance": empty_performance(),
        "static": static_summary(last_attempt.get("static")),
        "errors": last_attempt.get("errors", []),
        "warnings": [],
        "attempts": attempts,
        "final_code": last_attempt["code"],
        "shots": {"a": None, "b": None},
    }


def empty_a11y():
    return {"critical": 0, "serious": 0, "moderate": 0, "minor": 0, "violations": []}


def empty_performance():
    return {
        "long_tasks": 0,
        "long_task_ms": 0,
        "frame_ms": {"p50": None, "p95": None, "p99": None},
        "heap_mb": 0,
        "nodes": 0,
        "layouts": 0,
        "style_recalcs": 0,
        "script_ms": 0,
        "task_ms": 0,
    }


def empty_checker_report():
    return {
        "checks": {key: False for key in CHECK_WEIGHTS},
        "fps": 0,
        "errors": [],
        "warnings": [],
        "duration_s": 0,
        "a11y": empty_a11y(),
        "performance": empty_performance(),
    }


def static_quality(report):
    if not report or not report.get("ok"):
        return None
    value = (report.get("scores") or {}).get("static")
    return value if isinstance(value, (int, float)) else None


def static_summary(report):
    if not report:
        return None
    return {
        "ok": bool(report.get("ok")),
        "sloc": report.get("sloc", 0),
        "errors": (report.get("totals") or {}).get("errors", 0),
        "warnings": (report.get("totals") or {}).get("warnings", 0),
        "security_high": (report.get("security") or {}).get("high", 0),
        "security_medium": (report.get("security") or {}).get("medium", 0),
        "density": report.get("density") or {},
        "complexity": report.get("complexity") or {},
        "duplication": report.get("duplication") or {},
        "format": report.get("format") or {},
        "scores": report.get("scores") or {},
        "solid": report.get("solid"),
        "messages": (report.get("messages") or [])[:12],
        "error": report.get("error"),
        "tool_errors": report.get("tool_errors") or [],
    }


def quality_score(checks):
    return sum(weight for key, weight in CHECK_WEIGHTS.items() if checks.get(key))


def build_feedback(code_missing, report):
    problems = []
    if code_missing:
        problems.append("In deiner Antwort war kein vollständiges HTML-Dokument in einem ```html Codeblock enthalten.")
    js_errors = []
    for error in report.get("errors", []):
        if error == "Kein HTML-Code in der Antwort gefunden":
            continue
        if error.startswith(("Abgebrochen", "Browser-Check Timeout", "Statik-Check Timeout", "Checker-Timeout", "Kein Chromium")):
            problems.append("Die automatische Prüfung wurde nicht abgeschlossen: " + error)
        else:
            js_errors.append(error)
    for error in js_errors[:5]:
        problems.append("JavaScript-Fehler: " + error)
    checks = report.get("checks", {})
    if not code_missing and not checks.get("has_content"):
        problems.append("Die Seite rendert keinen sichtbaren Inhalt (Screenshot ist einfarbig/leer).")
    if not code_missing and not checks.get("animating"):
        problems.append("Die Szene ist statisch: zwei Screenshots im Abstand von Sekunden sind praktisch identisch, es ist keine Animation erkennbar.")
    return (
        "Deine Lösung hat die automatische Browser-Prüfung nicht bestanden.\n"
        "Probleme:\n- " + "\n- ".join(problems) + "\n\n"
        "Antworte mit dem vollständigen, korrigierten HTML-Dokument in einem einzigen ```html Codeblock. "
        "Keine Erklärungen außerhalb des Codeblocks."
    )


def run_task(provider, task, max_corrections, run_id, quick, tag="", progress=None):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": task["prompt"] + OUTPUT_RULE},
    ]
    attempts = []
    corrections = 0
    shot_dir = SHOTS / run_id
    shot_dir.mkdir(parents=True, exist_ok=True)
    shot_prefix = shot_dir / task["id"]
    for attempt_index in range(max_corrections + 1):
        check_cancel()
        check_task_timeout(provider)
        api_started = time.perf_counter()
        response = provider.chat(messages)
        api_seconds = time.perf_counter() - api_started
        check_cancel()
        check_task_timeout(provider)
        code = extract_html(response["content"])
        code_missing = code is None
        static_report = None
        if code_missing:
            report = dict(empty_checker_report(), errors=["Kein HTML-Code in der Antwort gefunden"])
        else:
            tmp_dir = Path(tempfile.mkdtemp(prefix="llmbench-"))
            html_path = tmp_dir / "candidate.html"
            html_path.write_text(code, encoding="utf-8")
            try:
                report = run_checker(html_path, shot_prefix, quick)
                static_report = run_static_check(html_path)
            finally:
                shutil.rmtree(tmp_dir, ignore_errors=True)
        check_cancel()
        score = quality_score(report["checks"])
        code_score = static_quality(static_report)
        attempts.append({
            "index": attempt_index,
            "kind": "initial" if attempt_index == 0 else "korrektur",
            "tokens": response["tokens"],
            "cost": response.get("cost") or {"usd": None, "source": None},
            "api_s": round(api_seconds, 2),
            "check_s": round(report.get("duration_s", 0), 2),
            "static_s": round((static_report or {}).get("duration_s", 0), 2),
            "checks": report["checks"],
            "quality": score,
            "fps": report.get("fps", 0),
            "diff_ratio": report.get("diff_ratio"),
            "distinct_colors": report.get("distinct_colors"),
            "load_ms": report.get("load_ms"),
            "a11y": report.get("a11y", empty_a11y()),
            "performance": report.get("performance", empty_performance()),
            "static_quality": code_score,
            "static": static_report,
            "errors": report.get("errors", []),
            "warnings": report.get("warnings", []),
            "code": code or "",
        })
        messages.append({"role": "assistant", "content": response["content"]})
        label = "Initial" if attempt_index == 0 else f"Korrektur {attempt_index}"
        code_text = f" · Code {code_score}%" if code_score is not None else ""
        print(f"  {tag}{task['title']} · {label}: Qualität {score}%{code_text} · FPS {report.get('fps', 0)} · {response['tokens']['total']} Tokens · {api_seconds:.1f}s API", flush=True)
        if progress:
            progress({"phase": "attempt", "task": task["title"], "attempt": label, "quality": score, "code_quality": code_score})
        if score == 100:
            break
        if attempt_index == max_corrections:
            break
        corrections += 1
        messages.append({"role": "user", "content": build_feedback(code_missing, report)})
    summary = summarize_attempts(attempts, corrections)
    last_attempt = attempts[-1]
    has_shots = (shot_dir / f"{task['id']}_a.png").exists() and (shot_dir / f"{task['id']}_b.png").exists()
    return {
        "id": task["id"],
        "title": task["title"],
        **summary,
        "fps": last_attempt.get("fps", 0),
        "checks": last_attempt["checks"],
        "a11y": last_attempt.get("a11y", empty_a11y()),
        "performance": last_attempt.get("performance", empty_performance()),
        "static": static_summary(last_attempt.get("static")),
        "errors": last_attempt.get("errors", []),
        "warnings": last_attempt.get("warnings", []),
        "attempts": attempts,
        "final_code": last_attempt["code"],
        "shots": {
            "a": f"shots/{run_id}/{task['id']}_a.png" if has_shots else None,
            "b": f"shots/{run_id}/{task['id']}_b.png" if has_shots else None,
        },
    }


def execute_run(provider, tasks, max_corrections, quick, demo, temperature=None, tag="", progress=None, timeout_min=0):
    run_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + slug(provider.model)
    print(f"\nRun {run_id} · Modell {provider.model} · Provider {provider.label}", flush=True)
    task_results = []
    aborted = False
    for index, task in enumerate(tasks):
        if CANCEL_EVENT is not None and CANCEL_EVENT.is_set():
            aborted = True
            task_results.extend({"id": t["id"], "title": t["title"], "error": "Abgebrochen"} for t in tasks[index:])
            break
        if progress:
            progress({"phase": "task_start", "task": task["title"], "completed": index})
        print(f"  {tag}Aufgabe: {task['title']}", flush=True)
        timed_out = threading.Event()
        provider._timeout_event = timed_out
        timer = None
        if timeout_min and timeout_min > 0:
            def on_timeout():
                timed_out.set()
                abort = getattr(provider, "abort", None)
                if abort:
                    abort()
            timer = threading.Timer(timeout_min * 60, on_timeout)
            timer.daemon = True
            timer.start()
        try:
            result = run_agent_task(provider, task, max_corrections, tag, progress) if task.get("lang") == "agents" else (run_code_task(provider, task, max_corrections, tag, progress) if task.get("lang") in ("python", "php", "reasoning", "texting", "context") else run_task(provider, task, max_corrections, run_id, quick, tag, progress))
            task_results.append(result)
            if progress:
                progress({"phase": "task_done", "task": task["title"], "completed": index + 1, "quality": result["quality"], "success": result["success"], "code_quality": result.get("static_quality")})
        except CancelledError:
            aborted = True
            task_results.extend({"id": t["id"], "title": t["title"], "error": "Abgebrochen"} for t in tasks[index:])
            break
        except Exception as err:
            if timed_out.is_set():
                print(f"  {tag}{task['title']} TIMEOUT nach {timeout_min:g} min – nächste Aufgabe", flush=True)
                task_results.append({"id": task["id"], "title": task["title"], "error": f"Timeout nach {timeout_min:g} min – Aufgabe übersprungen"})
            else:
                print(f"  {tag}{task['title']} ABBRUCH: {err}", flush=True)
                task_results.append({"id": task["id"], "title": task["title"], "error": str(err)})
            if progress:
                progress({"phase": "task_done", "task": task["title"], "completed": index + 1, "quality": None, "success": False})
            if CANCEL_EVENT is not None and CANCEL_EVENT.is_set():
                aborted = True
                task_results.extend({"id": t["id"], "title": t["title"], "error": "Abgebrochen"} for t in tasks[index + 1:])
                break
        finally:
            if timer is not None:
                timer.cancel()
            provider._timeout_event = None
            if timed_out.is_set():
                provider.aborted = False
                provider._conn = None
    run = {
        "run": {
            "id": run_id,
            "model": provider.model,
            "provider": provider.label,
            "timestamp": now_iso(),
            "max_corrections": max_corrections,
            "demo": demo,
            "temperature": temperature,
            "aborted": aborted,
        },
        "tasks": task_results,
    }
    with DATA_LOCK:
        RESULTS.mkdir(parents=True, exist_ok=True)
        (RESULTS / f"{run_id}.json").write_text(json.dumps(run, ensure_ascii=False, indent=2), encoding="utf-8")
        rebuild_data()
    print_summary(run, tag)
    return run


def print_summary(run, tag=""):
    ok_tasks = [t for t in run["tasks"] if "error" not in t]
    print(f"\n  {tag}Zusammenfassung {run['run']['model']}:", flush=True)
    for task in run["tasks"]:
        if "error" in task:
            print(f"  {tag}{task['title']:<30} FEHLER: {task['error'][:80]}", flush=True)
            continue
        status = "BESTANDEN" if task["success"] else "DURCHGEFALLEN"
        cost_text = f"${task['cost']['usd']:.4f}" if task.get("cost", {}).get("usd") is not None else "–"
        code_text = f" · Code {task['static_quality']:>3}%" if isinstance(task.get("static_quality"), (int, float)) else ""
        print(
            f"  {tag}{task['title']:<30} Qualität {task['quality']:>3}%{code_text} · "
            f"{task['tokens']['total']:>7} Tokens · {cost_text:>9} · {task['duration_s']:>6.1f}s · "
            f"{task['corrections']} Korrekturen · {status}",
            flush=True,
        )
    if ok_tasks:
        avg_quality = sum(t["quality"] for t in ok_tasks) / len(ok_tasks)
        code_tasks = [t for t in ok_tasks if isinstance(t.get("static_quality"), (int, float))]
        avg_code = sum(t["static_quality"] for t in code_tasks) / len(code_tasks) if code_tasks else None
        total_tokens = sum(t["tokens"]["total"] for t in ok_tasks)
        total_time = sum(t["duration_s"] for t in ok_tasks)
        total_corrections = sum(t["corrections"] for t in ok_tasks)
        code_summary = f" · Ø Code {avg_code:.0f}%" if avg_code is not None else ""
        print(
            f"  {tag}Ø Qualität {avg_quality:.0f}%{code_summary} · Σ Tokens {total_tokens} · "
            f"Σ Zeit {total_time:.1f}s · Σ Korrekturen {total_corrections}",
            flush=True,
        )


def rebuild_data():
    WEB.mkdir(exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    runs = []
    if RESULTS.exists():
        for file in sorted(RESULTS.glob("*.json")):
            try:
                data = json.loads(file.read_text(encoding="utf-8"))
            except json.JSONDecodeError as err:
                print(f"Warnung: {file.name} übersprungen ({err})")
                continue
            meta = data.get("run") if isinstance(data, dict) else None
            if not isinstance(meta, dict) or not isinstance(meta.get("timestamp"), str) or not isinstance(data.get("tasks"), list):
                print(f"Warnung: {file.name} übersprungen (ungültiges Run-Format)")
                continue
            runs.append(data)
    runs.sort(key=lambda r: r["run"]["timestamp"])
    payload = {"generated": now_iso(), "runs": runs}
    target = DATA_DIR / "data.js"
    target.write_text(
        "window.BENCH_DATA = " + json.dumps(payload, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    return len(runs)


def build_export_html():
    rebuild_data()
    raw = (DATA_DIR / "data.js").read_text(encoding="utf-8")
    bench_data = json.loads(raw[len("window.BENCH_DATA = "):].rstrip().rstrip(";"))
    if not bench_data.get("runs"):
        raise RuntimeError("Keine Ergebnisse zum Exportieren")
    for run in bench_data["runs"]:
        for task in run["tasks"]:
            shots = task.get("shots") or {}
            for key in ("a", "b"):
                ref = shots.get(key)
                if not ref:
                    continue
                rel = ref[len("shots/"):] if ref.startswith("shots/") else ref
                img = SHOTS / rel
                if img.exists():
                    shots[key] = "data:image/png;base64," + base64.b64encode(img.read_bytes()).decode()
    css = (WEB / "style.css").read_text(encoding="utf-8")
    i18n = (WEB / "i18n.js").read_text(encoding="utf-8")
    app = (WEB / "app.js").read_text(encoding="utf-8")
    index = (WEB / "index.html").read_text(encoding="utf-8")
    favicon = base64.b64encode((WEB / "favicon.svg").read_bytes()).decode()
    body = re.search(r"<body>(.*)</body>", index, re.S).group(1)
    for tag in ('<script src="../data.js"></script>', '<script src="i18n.js"></script>', '<script src="app.js"></script>'):
        body = body.replace(tag, "")
    body = body.replace(
        '<button class="btn primary" id="open-test">Neuer Test</button>',
        '<button class="btn primary" id="open-test">Neuer Test</button><span class="export-badge" data-i18n="export.badge">Test Export</span>',
    )
    data_script = "window.BENCH_DATA = " + json.dumps(bench_data, ensure_ascii=False) + ";\n"
    data_script = re.sub(r"</script", lambda m: "<\\/script", data_script, flags=re.IGNORECASE)
    export_css = (
        ".export-badge{display:none;align-items:center;gap:6px;padding:6px 12px;border-radius:8px;"
        "border:1px solid rgba(52,211,153,.4);background:rgba(52,211,153,.08);color:var(--good);font-size:.8rem;font-weight:650;}"
        ".export-mode #open-test,.export-mode #open-export{display:none!important;}"
        ".export-mode #reset-area-main{display:none!important;}"
        ".export-mode .export-badge{display:inline-flex;}"
    )
    export_script = "document.body.classList.add('export-mode');"
    return (
        '<!DOCTYPE html>\n<html lang="de">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        '<title>LLM Benchmark</title>\n'
        f'<link rel="icon" type="image/svg+xml" href="data:image/svg+xml;base64,{favicon}">\n'
        f'<style>{css}{export_css}</style>\n</head>\n<body>{body}\n'
        f'<script>{data_script}</script>\n<script>{i18n}</script>\n<script>{app}</script>\n'
        f'<script>{export_script}</script>\n</body>\n</html>\n'
    )


def select_tasks(spec):
    if spec == "all":
        return TASKS
    wanted = [s.strip() for s in spec.split(",") if s.strip()]
    selected = [t for t in TASKS if t["id"] in wanted]
    missing = set(wanted) - {t["id"] for t in selected}
    if missing:
        raise SystemExit(f"Unbekannte Task-IDs: {', '.join(sorted(missing))}. Verfügbar: {', '.join(t['id'] for t in TASKS)}")
    return selected


def demo_task_list(tasks):
    return [t for t in tasks if t["id"] in DEMO_SOLUTIONS]


def resolve_api(args):
    cfg = load_config()
    api_key = args.api_key if args.api_key is not None else (cfg["api_key"] or os.environ.get("OPENAI_API_KEY", ""))
    if args.base_url:
        base_url = args.base_url
    elif cfg["base_url_from_file"]:
        base_url = cfg["base_url"]
    else:
        base_url = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
    return api_key, base_url


def run_providers_parallel(providers, tasks, max_corrections, quick, demo, temperature=None, timeout_min=0):
    def single(provider):
        tag = f"[{provider.model}] " if len(providers) > 1 else ""
        return execute_run(provider, tasks, max_corrections, quick, demo, temperature, tag, timeout_min=timeout_min)

    if len(providers) == 1:
        return [single(providers[0])]
    with ThreadPoolExecutor(max_workers=len(providers)) as pool:
        return list(pool.map(single, providers))


def resolve_provider_api(provider_id, args, cfg):
    pcfg = cfg["providers"][provider_id]
    if provider_id == (args.provider or "openrouter"):
        if provider_id == "openrouter":
            return resolve_api(args)
        api_key = args.api_key if args.api_key is not None else pcfg["api_key"]
        base_url = args.base_url or pcfg["base_url"]
        return api_key, base_url
    return pcfg["api_key"], pcfg["base_url"]


def parse_model_spec(token, default_provider):
    if "::" in token:
        provider_id, model_id = token.split("::", 1)
        return provider_id.strip(), model_id.strip()
    return default_provider, token


def command_run(args):
    default_provider = args.provider or "openrouter"
    if default_provider not in PROVIDERS:
        raise SystemExit(f"Unbekannter Anbieter: {default_provider}. Verfügbar: {', '.join(PROVIDER_ORDER)}")
    tokens = [m.strip() for m in args.models.split(",") if m.strip()] if args.models else ([args.model] if args.model else [])
    if not tokens:
        raise SystemExit("Bitte --model oder --models angeben.")
    specs = [parse_model_spec(token, default_provider) for token in tokens]
    for pid, _ in specs:
        if pid not in PROVIDERS:
            raise SystemExit(f"Unbekannter Anbieter: {pid}. Verfügbar: {', '.join(PROVIDER_ORDER)}")
    model_ids = [mid for _, mid in specs]
    if len(model_ids) > MAX_PARALLEL:
        raise SystemExit(f"Maximal {MAX_PARALLEL} Modelle gleichzeitig, bekommen: {len(model_ids)}")
    duplicates = sorted({m for m in model_ids if model_ids.count(m) > 1})
    if duplicates:
        raise SystemExit(f"Doppelte Modell-IDs: {', '.join(duplicates)}")
    if args.max_corrections < 0:
        raise SystemExit("--max-corrections muss >= 0 sein.")
    cfg = load_config()
    for pid, _ in specs:
        try:
            validate_temperature(pid, args.temperature)
        except RuntimeError as err:
            raise SystemExit(str(err))
    providers = []
    for pid, mid in specs:
        api_key, base_url = resolve_provider_api(pid, args, cfg)
        if not api_key:
            if pid == "openrouter":
                if "openrouter.ai" in base_url:
                    raise SystemExit("Kein API-Key. Hinterlegen mit: python3 bench.py config --api-key sk-or-…")
            else:
                raise SystemExit(f"Kein API-Key für {PROVIDERS[pid]['name']}. Hinterlegen mit: python3 bench.py config --provider {pid} --api-key …")
        try:
            validate_provider_key(pid, api_key)
        except RuntimeError as err:
            raise SystemExit(str(err))
        providers.append(OpenAIProvider(mid, base_url, api_key, args.temperature, args.timeout, provider_id=pid, label=provider_label(pid, base_url)))
    tasks = select_tasks(args.tasks)
    run_providers_parallel(providers, tasks, args.max_corrections, args.quick, False, args.temperature, args.timeout_min)
    print(f"\nReport: {(WEB / 'index.html').as_uri()}")


def command_demo(args):
    providers = [DemoProvider(p) for p in DEMO_PROFILES]
    run_providers_parallel(providers, demo_task_list(TASKS), 3, True, True)
    print(f"\nReport: {(WEB / 'index.html').as_uri()}")


def command_selftest(args):
    failures = 0
    for task in demo_task_list(TASKS):
        tmp_dir = Path(tempfile.mkdtemp(prefix="llmbench-selftest-"))
        html_path = tmp_dir / "reference.html"
        html_path.write_text(DEMO_SOLUTIONS[task["id"]], encoding="utf-8")
        shot_prefix = tmp_dir / task["id"]
        try:
            report = run_checker(html_path, shot_prefix, True)
            static_report = run_static_check(html_path)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        checks = report["checks"]
        static_ok = bool(static_report.get("ok"))
        passed = all(checks.values()) and static_ok
        if not passed:
            failures += 1
        detail = ", ".join(f"{k}={'ja' if v else 'NEIN'}" for k, v in checks.items())
        code_score = static_quality(static_report)
        code_text = f" · Code {code_score}%" if code_score is not None else " · Code NEIN"
        print(f"  {task['id']:<16} {'PASS' if passed else 'FAIL'} · {detail}{code_text} · FPS {report.get('fps', 0)}")
        for error in report.get("errors", []):
            print(f"    Fehler: {error}")
        for error in static_report.get("tool_errors", []):
            print(f"    Statik: {error}")
        if static_report.get("error"):
            print(f"    Statik: {static_report['error']}")
    if failures:
        raise SystemExit(f"{failures} Selftests fehlgeschlagen")
    print("Alle Selftests bestanden.")


def command_report(args):
    count = rebuild_data()
    print(f"{count} Runs im Report. Öffne: {(WEB / 'index.html').as_uri()}")


def command_config(args):
    if args.provider and args.provider not in PROVIDERS:
        raise SystemExit(f"Unbekannter Anbieter: {args.provider}. Verfügbar: {', '.join(PROVIDER_ORDER)}")
    provider = args.provider or "openrouter"
    if args.api_key is not None or args.base_url is not None:
        save_config(args.api_key, args.base_url, provider)
    cfg = load_config()
    for pid in ([provider] if args.provider else PROVIDER_ORDER):
        p = cfg["providers"][pid]
        print(f"{p['name']}:")
        print(f"  Base-URL: {p['base_url']}")
        print(f"  API-Key:  {mask_key(p['api_key'])} ({'config.json' if p['from_file'] else 'Umgebung'})")


def parse_price_per_mtok(value):
    try:
        return float(value) * 1_000_000
    except (TypeError, ValueError):
        return None


def request_model_list(pcfg):
    request = urllib.request.Request(
        pcfg["base_url"].rstrip("/") + "/models",
        headers={"Authorization": "Bearer " + pcfg["api_key"]},
    )
    try:
        with urllib.request.urlopen(request, timeout=30, context=ssl_context()) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"Modell-Liste HTTP {err.code}: {body}") from err
    except urllib.error.URLError as err:
        raise RuntimeError(f"Modell-Liste nicht erreichbar: {err.reason}") from err
    models = []
    for entry in data.get("data", []):
        pricing = entry.get("pricing") or {}
        model = {
            "id": entry.get("id"),
            "name": entry.get("name") or entry.get("id"),
            "context": entry.get("context_length") or 0,
        }
        prompt_price = parse_price_per_mtok(pricing.get("prompt"))
        completion_price = parse_price_per_mtok(pricing.get("completion"))
        if prompt_price is not None and completion_price is not None:
            model["price_per_mtok"] = round(prompt_price, 2)
            model["price_completion_per_mtok"] = round(completion_price, 2)
        models.append(model)
    return models


def build_provider_models(provider_id, cfg):
    spec = PROVIDERS[provider_id]
    pcfg = cfg["providers"][provider_id]
    validate_provider_key(provider_id, pcfg["api_key"])
    defaults = spec.get("model_defaults") or {}
    if spec.get("static_catalog"):
        models = [{"id": mid, "name": mid, "context": 0} for mid in defaults]
    else:
        models = request_model_list(pcfg)
    if not models:
        raise RuntimeError("Modell-Liste leer: die API hat keine Modelle geliefert")
    for model in models:
        default = defaults.get(model["id"])
        if not default:
            continue
        if not model["context"] and default.get("context"):
            model["context"] = default["context"]
        if "price_completion_per_mtok" not in model and "prompt" in default and "completion" in default:
            model["price_per_mtok"] = default["prompt"]
            model["price_completion_per_mtok"] = default["completion"]
    models.sort(key=lambda m: m["id"])
    return with_provider(models, provider_id)


def fresh_cached_models(provider_id, refresh):
    if refresh:
        return None
    section = (load_models_cache().get("providers") or {}).get(provider_id)
    if not section or not section.get("models"):
        return None
    try:
        fetched = datetime.fromisoformat(section["fetched"])
    except (KeyError, TypeError, ValueError):
        return None
    if (datetime.now(timezone.utc) - fetched).total_seconds() >= 86400:
        return None
    return with_provider(section["models"], provider_id)


def fetch_models(refresh=False):
    cfg = load_config()
    active = [pid for pid in PROVIDER_ORDER if cfg["providers"][pid]["api_key"]]
    if not active:
        raise RuntimeError("Kein API-Key konfiguriert. Bitte im Test-Fenster hinterlegen oder: python3 bench.py config --provider openrouter --api-key …")
    sections = dict(load_models_cache().get("providers") or {})
    merged = []
    errors = {}
    changed = False
    for pid in active:
        cached = fresh_cached_models(pid, refresh)
        if cached is not None:
            merged.extend(cached)
            continue
        try:
            models = build_provider_models(pid, cfg)
        except RuntimeError as err:
            errors[pid] = str(err)
            merged.extend(with_provider(sections.get(pid, {}).get("models", []), pid))
            continue
        sections[pid] = {"fetched": now_iso(), "models": models}
        changed = True
        merged.extend(models)
    if changed:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        MODELS_CACHE.write_text(json.dumps({"version": MODELS_CACHE_VERSION, "providers": sections}, ensure_ascii=False), encoding="utf-8")
    merged.sort(key=lambda m: (PROVIDER_ORDER.index(m["provider"]), m["id"]))
    if not merged and errors:
        raise RuntimeError(" · ".join(f"{PROVIDERS[pid]['name']}: {msg}" for pid, msg in errors.items()))
    return merged, errors


def to_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_openrouter_credits(data):
    info = data.get("data") or {}
    total_credits = info.get("total_credits")
    total_usage = info.get("total_usage")
    if not isinstance(total_credits, (int, float)) or not isinstance(total_usage, (int, float)):
        return {"supported": True, "balance": None, "error": "Unerwartetes Guthaben-Antwortformat"}
    return {
        "supported": True,
        "balance": round(total_credits - total_usage, 6),
        "total_credits": total_credits,
        "total_usage": total_usage,
    }


def parse_deepseek_credits(data):
    infos = data.get("balance_infos")
    if not isinstance(infos, list):
        return {"supported": True, "balance": None, "error": "Unerwartetes Guthaben-Antwortformat"}
    balances = []
    for info in infos:
        if not isinstance(info, dict):
            continue
        total = to_float(info.get("total_balance"))
        if total is None:
            continue
        balances.append({
            "currency": info.get("currency") or "",
            "total": total,
            "granted": to_float(info.get("granted_balance")),
            "topped_up": to_float(info.get("topped_up_balance")),
        })
    if not balances:
        return {"supported": True, "balance": None, "error": "Unerwartetes Guthaben-Antwortformat"}
    return {
        "supported": True,
        "balance": None,
        "balances": balances,
        "is_available": data.get("is_available"),
    }


def parse_kimi_credits(data):
    info = data.get("data") or {}
    available = to_float(info.get("available_balance"))
    if available is None:
        return {"supported": True, "balance": None, "error": "Unerwartetes Guthaben-Antwortformat"}
    return {
        "supported": True,
        "balance": None,
        "balances": [{
            "currency": "USD",
            "total": round(available, 6),
            "voucher": to_float(info.get("voucher_balance")),
            "cash": to_float(info.get("cash_balance")),
        }],
        "is_available": available > 0,
    }


CREDITS_PARSERS = {"openrouter": parse_openrouter_credits, "deepseek": parse_deepseek_credits, "kimi": parse_kimi_credits}


def credits_urls(provider_id, base_url):
    path = PROVIDERS.get(provider_id, {}).get("credits_path")
    if not path:
        return []
    base = base_url.rstrip("/")
    urls = [base + path]
    if base.endswith("/v1"):
        urls.append(base[: -len("/v1")] + path)
    return urls


def fetch_provider_credits(provider_id):
    cfg = load_config()
    pcfg = cfg["providers"][provider_id]
    if not pcfg["api_key"]:
        return {"supported": False}
    if provider_id == "openrouter" and "openrouter.ai" not in pcfg["base_url"]:
        return {"supported": False}
    urls = credits_urls(provider_id, pcfg["base_url"])
    parser = CREDITS_PARSERS.get(provider_id)
    if not urls or parser is None:
        return {"supported": False}
    last_error = "Guthaben-Abfrage nicht möglich"
    for url in urls:
        request = urllib.request.Request(url, headers={"Authorization": "Bearer " + pcfg["api_key"]})
        try:
            with urllib.request.urlopen(request, timeout=15, context=ssl_context()) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as err:
            body = err.read().decode("utf-8", errors="replace")[:400]
            last_error = f"Guthaben-Abfrage HTTP {err.code}: {body}"
            if err.code == 404:
                continue
            return {"supported": True, "balance": None, "error": last_error}
        except (OSError, ValueError) as err:
            return {"supported": True, "balance": None, "error": f"Guthaben-Abfrage nicht möglich: {err}"}
        return parser(data)
    return {"supported": True, "balance": None, "error": last_error}


def fetch_credits():
    return fetch_provider_credits("openrouter")


def command_models(args):
    try:
        models, errors = fetch_models(args.refresh)
    except RuntimeError as err:
        raise SystemExit(str(err))
    for pid, msg in errors.items():
        print(f"Warnung: {PROVIDERS[pid]['name']}: {msg}")
    print(f"{len(models)} Modelle verfügbar (Cache: models_cache.json). Beispiele:")
    for model in models[:15]:
        print(f"  {model['provider_name']:<12} {model['id']:<45} {model['name']}")
    print("Auswahl im Report: python3 bench.py serve")


def resolve_model_specs(raw_models, cfg):
    specs = []
    catalog = None
    for item in raw_models:
        if isinstance(item, str):
            model_id, provider_id = item, None
        elif isinstance(item, dict) and isinstance(item.get("id"), str) and (item.get("provider") is None or isinstance(item.get("provider"), str)):
            model_id, provider_id = item["id"], item.get("provider")
        else:
            raise RuntimeError("models muss eine Liste von Modell-IDs oder Objekten mit id und provider sein")
        if provider_id is None:
            if catalog is None:
                catalog = cached_catalog()
            matches = [m["provider"] for m in catalog if m["id"] == model_id]
            keyed_matches = [pid for pid in matches if cfg["providers"][pid]["api_key"]]
            if keyed_matches:
                provider_id = keyed_matches[0]
            elif matches:
                provider_id = matches[0]
            else:
                keyed = [pid for pid in PROVIDER_ORDER if cfg["providers"][pid]["api_key"]]
                if "openrouter" in keyed:
                    provider_id = "openrouter"
                elif len(keyed) == 1:
                    provider_id = keyed[0]
                else:
                    raise RuntimeError(f"Modell '{model_id}' keinem Anbieter zuordenbar. Bitte Anbieter angeben.")
        if provider_id not in PROVIDERS:
            raise RuntimeError(f"Unbekannter Anbieter: {provider_id}")
        if not cfg["providers"][provider_id]["api_key"]:
            raise RuntimeError(f"Kein API-Key für {PROVIDERS[provider_id]['name']} konfiguriert. Bitte im Test-Fenster hinterlegen oder: python3 bench.py config --provider {provider_id} --api-key …")
        validate_provider_key(provider_id, cfg["providers"][provider_id]["api_key"])
        specs.append({"id": model_id, "provider": provider_id})
    ids = [s["id"] for s in specs]
    duplicates = sorted({m for m in ids if ids.count(m) > 1})
    if duplicates:
        raise RuntimeError(f"Doppelte Modell-IDs: {', '.join(duplicates)}")
    return specs


def start_job(model_specs, demo, quick, max_corrections, temperature, task_ids=None, timeout_min=0):
    global JOB, CANCEL_EVENT
    tasks = select_tasks(",".join(task_ids)) if task_ids is not None else TASKS
    if demo:
        tasks = demo_task_list(tasks)
        if not tasks:
            raise RuntimeError("Keine Demo-Aufgaben in der Auswahl.")
    with JOB_LOCK:
        if JOB and not JOB["done"]:
            raise RuntimeError("Es läuft bereits ein Test-Job.")
        CANCEL_EVENT = threading.Event()
        CURRENT_PROVIDERS.clear()
        JOB = {
            "id": datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"),
            "started": now_iso(),
            "demo": demo,
            "done": False,
            "cancel_requested": False,
            "models": {
                spec["id"]: {"status": "pending", "completed": 0, "total": len(tasks), "current": None, "run_id": None, "error": None}
                for spec in model_specs
            },
        }
    cfg = load_config()

    def progress_for(model):
        def cb(info):
            with JOB_LOCK:
                state = JOB["models"][model]
                if info["phase"] == "task_start":
                    state["current"] = {"task": info["task"], "attempt": "läuft", "quality": None, "code_quality": None}
                elif info["phase"] == "attempt":
                    state["current"] = {"task": info["task"], "attempt": info["attempt"], "quality": info["quality"], "code_quality": info.get("code_quality")}
                elif info["phase"] == "task_done":
                    state["completed"] = info["completed"]
                    state["current"] = None
        return cb

    def single(spec):
        model = spec["id"]
        with JOB_LOCK:
            JOB["models"][model]["status"] = "running"
        try:
            if demo:
                profile = next(p for p in DEMO_PROFILES if p["model"] == model)
                provider = DemoProvider(profile)
            else:
                pcfg = cfg["providers"][spec["provider"]]
                provider = OpenAIProvider(model, pcfg["base_url"], pcfg["api_key"], temperature, 300, provider_id=spec["provider"], label=provider_label(spec["provider"], pcfg["base_url"]))
            CURRENT_PROVIDERS[model] = provider
            tag = f"[{model}] " if len(model_specs) > 1 else ""
            run = execute_run(provider, tasks, max_corrections, quick, demo, temperature, tag, progress_for(model), timeout_min)
            with JOB_LOCK:
                JOB["models"][model]["status"] = "cancelled" if run["run"].get("aborted") else "done"
                JOB["models"][model]["run_id"] = run["run"]["id"]
        except Exception as err:
            with JOB_LOCK:
                cancelled = CANCEL_EVENT is not None and CANCEL_EVENT.is_set()
                JOB["models"][model]["status"] = "cancelled" if cancelled else "error"
                JOB["models"][model]["error"] = None if cancelled else str(err)

    def worker():
        with ThreadPoolExecutor(max_workers=len(model_specs)) as pool:
            list(pool.map(single, model_specs))
        with JOB_LOCK:
            JOB["done"] = True

    threading.Thread(target=worker, daemon=True).start()
    return JOB["id"]


def cancel_job():
    with JOB_LOCK:
        if not JOB or JOB["done"]:
            raise RuntimeError("Kein laufender Test-Job.")
        JOB["cancel_requested"] = True
    if CANCEL_EVENT is not None:
        CANCEL_EVENT.set()
    for provider in list(CURRENT_PROVIDERS.values()):
        abort = getattr(provider, "abort", None)
        if abort:
            abort()
    with PROC_LOCK:
        procs = list(ACTIVE_PROCS)
    for proc in procs:
        kill_process_group(proc)


def reset_all():
    global JOB
    with JOB_LOCK:
        if JOB and not JOB["done"]:
            raise RuntimeError("Es läuft noch ein Test. Bitte zuerst abbrechen.")
    with DATA_LOCK:
        removed = 0
        if RESULTS.exists():
            for file in RESULTS.iterdir():
                if file.suffix == ".json":
                    file.unlink()
                    removed += 1
        if SHOTS.exists():
            for child in SHOTS.iterdir():
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)
                else:
                    child.unlink()
        rebuild_data()
    with JOB_LOCK:
        JOB = None
        CURRENT_PROVIDERS.clear()
    return removed


class ServeHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB), **kwargs)

    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def send_json(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/data.js":
            target = DATA_DIR / "data.js"
            body = target.read_bytes() if target.exists() else b"window.BENCH_DATA = {\"generated\": null, \"runs\": []};\n"
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/config":
            self.send_json(200, config_payload(load_config()))
        elif path == "/api/models":
            refresh = "refresh=1" in (urlparse(self.path).query or "")
            try:
                models, errors = fetch_models(refresh)
                self.send_json(200, {"models": models, "errors": errors})
            except RuntimeError as err:
                self.send_json(200, {"models": [], "error": str(err)})
        elif path == "/api/credits":
            query = urlparse(self.path).query or ""
            provider_id = "openrouter"
            for part in query.split("&"):
                if part.startswith("provider="):
                    provider_id = urllib.parse.unquote(part[len("provider="):])
            if provider_id not in PROVIDERS:
                self.send_json(400, {"error": f"Unbekannter Anbieter: {provider_id}"})
                return
            self.send_json(200, fetch_provider_credits(provider_id))
        elif path == "/api/jobs":
            with JOB_LOCK:
                self.send_json(200, JOB or {})
        elif path == "/api/server":
            self.send_json(200, SERVER_INFO or {})
        elif path == "/api/export":
            query = urlparse(self.path).query or ""
            filename = "llm-benchmark-export.html"
            for part in query.split("&"):
                if part.startswith("filename="):
                    filename = urllib.parse.unquote(part[len("filename="):])
            filename = re.sub(r"[^A-Za-z0-9._-]", "-", filename).strip("-") or "llm-benchmark-export.html"
            if not filename.endswith(".html"):
                filename += ".html"
            try:
                html = build_export_html()
            except RuntimeError as err:
                self.send_json(400, {"error": str(err)})
                return
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path.startswith("/shots/"):
            target = (SHOTS / path[len("/shots/"):]).resolve()
            root = SHOTS.resolve()
            if not str(target).startswith(str(root) + os.sep) or not target.is_file():
                self.send_error(404)
            else:
                body = target.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
        else:
            super().do_GET()

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/reset":
            try:
                removed = reset_all()
            except RuntimeError as err:
                self.send_json(409, {"error": str(err)})
                return
            self.send_json(200, {"ok": True, "removed_runs": removed})
            return
        if path == "/api/cancel":
            try:
                cancel_job()
            except RuntimeError as err:
                self.send_json(409, {"error": str(err)})
                return
            self.send_json(200, {"ok": True})
            return
        if path == "/api/config":
            length = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self.send_json(400, {"error": "Ungültiges JSON"})
                return
            if not isinstance(body, dict):
                self.send_json(400, {"error": "JSON-Objekt erwartet"})
                return
            api_key = body.get("api_key")
            base_url = body.get("base_url")
            provider = body.get("provider") or "openrouter"
            if api_key is not None and not isinstance(api_key, str):
                self.send_json(400, {"error": "api_key muss ein String sein"})
                return
            if base_url is not None and not isinstance(base_url, str):
                self.send_json(400, {"error": "base_url muss ein String sein"})
                return
            if not isinstance(provider, str) or provider not in PROVIDERS:
                self.send_json(400, {"error": f"Unbekannter Anbieter: {provider}"})
                return
            save_config(api_key, base_url, provider)
            self.send_json(200, config_payload(load_config()))
            return
        if path != "/api/run":
            self.send_json(404, {"error": "Unbekannter Endpunkt"})
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(length).decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self.send_json(400, {"error": "Ungültiges JSON"})
            return
        if not isinstance(body, dict):
            self.send_json(400, {"error": "JSON-Objekt erwartet"})
            return
        models = body.get("models") or []
        demo = bool(body.get("demo"))
        if not isinstance(models, list) or not models or not all(isinstance(m, (str, dict)) for m in models):
            self.send_json(400, {"error": "models muss eine Liste von Modell-IDs sein"})
            return
        if len(models) > MAX_PARALLEL:
            self.send_json(400, {"error": f"Maximal {MAX_PARALLEL} Modelle gleichzeitig"})
            return
        ids = [m if isinstance(m, str) else m.get("id") for m in models]
        if not all(isinstance(m, str) and m for m in ids):
            self.send_json(400, {"error": "models muss eine Liste von Modell-IDs oder Objekten mit id und provider sein"})
            return
        duplicates = sorted({m for m in ids if ids.count(m) > 1})
        if duplicates:
            self.send_json(400, {"error": f"Doppelte Modell-IDs: {', '.join(duplicates)}"})
            return
        tasks_spec = body.get("tasks")
        if tasks_spec is not None and (not isinstance(tasks_spec, list) or not tasks_spec or not all(isinstance(t, str) for t in tasks_spec)):
            self.send_json(400, {"error": "tasks muss eine nicht-leere Liste von Task-IDs sein"})
            return
        if demo:
            unknown = [m for m in ids if m not in [p["model"] for p in DEMO_PROFILES]]
            if unknown:
                self.send_json(400, {"error": f"Unbekannte Demo-Modelle: {', '.join(unknown)}"})
                return
            model_specs = [{"id": m, "provider": "demo"} for m in ids]
        else:
            cfg = load_config()
            if not cfg["has_any_key"]:
                self.send_json(400, {"error": "Kein API-Key konfiguriert. Bitte im Test-Fenster hinterlegen oder: python3 bench.py config --provider openrouter --api-key …"})
                return
            try:
                model_specs = resolve_model_specs(models, cfg)
            except RuntimeError as err:
                self.send_json(400, {"error": str(err)})
                return
        try:
            max_corrections = int(body.get("max_corrections", 3))
            temperature = float(body.get("temperature", 0.2))
            timeout_min = float(body.get("timeout_min", 0))
        except (TypeError, ValueError):
            self.send_json(400, {"error": "max_corrections, temperature und timeout_min müssen Zahlen sein"})
            return
        if timeout_min < 0:
            self.send_json(400, {"error": "timeout_min muss >= 0 sein"})
            return
        if max_corrections < 0:
            self.send_json(400, {"error": "max_corrections muss >= 0 sein"})
            return
        for spec in model_specs:
            try:
                validate_temperature(spec["provider"], temperature)
            except RuntimeError as err:
                self.send_json(400, {"error": str(err)})
                return
        try:
            job_id = start_job(model_specs, demo, bool(body.get("quick")), max_corrections, temperature, body.get("tasks"), timeout_min)
        except RuntimeError as err:
            self.send_json(409, {"error": str(err)})
            return
        except SystemExit as err:
            self.send_json(400, {"error": str(err)})
            return
        self.send_json(200, {"job_id": job_id})


def local_ip():
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return "127.0.0.1"
    finally:
        sock.close()


def command_serve(args):
    global SERVER_INFO
    rebuild_data()
    try:
        server = ThreadingHTTPServer((args.host, args.port), ServeHandler)
    except OSError as err:
        raise SystemExit(f"Port {args.port} kann nicht gebunden werden ({err}). Anderen Port wählen: python3 bench.py serve --port 8791")
    ip = local_ip()
    SERVER_INFO = {
        "bind": args.host,
        "port": args.port,
        "ip": ip,
        "hostname": socket.gethostname(),
        "started": now_iso(),
    }
    print("Server gestartet:", flush=True)
    print(f"  Bind:            {args.host}:{args.port}", flush=True)
    print(f"  IP (Container/Netz): http://{ip}:{args.port}", flush=True)
    print(f"  Lokal (Host-Mapping): http://127.0.0.1:{args.port}", flush=True)
    print(f"  Hostname:        {socket.gethostname()}", flush=True)
    print("Beenden mit Ctrl+C.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer beendet.")


def main():
    if sys.version_info < (3, 10):
        raise SystemExit(f"Python >= 3.10 erforderlich (gefunden: {sys.version.split()[0]}). Die Python-Coding-Checks verwenden match-Statements und moderne Typsyntax.")
    parser = argparse.ArgumentParser(description="LLM-Benchmark: testet LLMs in sechs Task-Gruppen (Physik & Animation, Coding, Reasoning, Texting, Agents & Tool Use, Long Context) mit deterministischen Checks und vergleicht die Modelle im HTML-Report")
    sub = parser.add_subparsers(dest="command", required=True)

    run_parser = sub.add_parser("run", help="Echtes LLM über OpenAI-kompatible API testen (bis zu 4 parallel)")
    run_parser.add_argument("--model", default=None)
    run_parser.add_argument("--models", default=None, help="Kommagetrennte Liste, max. 4, laufen parallel. Anbieter pro Modell als Präfix: deepseek::deepseek-flash")
    run_parser.add_argument("--provider", default=None, help=f"Anbieter für Modelle ohne Präfix ({', '.join(PROVIDER_ORDER)}), Standard: openrouter")
    run_parser.add_argument("--base-url", default=None)
    run_parser.add_argument("--api-key", default=None)
    run_parser.add_argument("--temperature", type=float, default=0.2)
    run_parser.add_argument("--max-corrections", type=int, default=3)
    run_parser.add_argument("--timeout-min", type=float, default=0)
    run_parser.add_argument("--tasks", default="all")
    run_parser.add_argument("--quick", action="store_true")
    run_parser.add_argument("--timeout", type=int, default=300)
    run_parser.set_defaults(func=command_run)

    demo_parser = sub.add_parser("demo", help="Demo-Runs ohne API-Key (simulierte Modelle, echte Browser-Checks)")
    demo_parser.set_defaults(func=command_demo)

    selftest_parser = sub.add_parser("selftest", help="Browser-Checker gegen Referenz-Animationen verifizieren")
    selftest_parser.set_defaults(func=command_selftest)

    report_parser = sub.add_parser("report", help="data.js aus results/ neu erzeugen")
    report_parser.set_defaults(func=command_report)

    config_parser = sub.add_parser("config", help="Anbieter-Konfiguration anzeigen oder setzen (OpenRouter, MiniMax, DeepSeek, Alibaba Cloud, Z.ai, Moonshot AI)")
    config_parser.add_argument("--provider", default=None, help=f"Anbieter ({', '.join(PROVIDER_ORDER)}), Standard: openrouter")
    config_parser.add_argument("--api-key", default=None)
    config_parser.add_argument("--base-url", default=None)
    config_parser.set_defaults(func=command_config)

    models_parser = sub.add_parser("models", help="Verfügbare Modelle aller konfigurierten Anbieter laden und cachen")
    models_parser.add_argument("--refresh", action="store_true")
    models_parser.set_defaults(func=command_models)

    serve_parser = sub.add_parser("serve", help="Report im Browser mit Test-Steuerung (Dropdown, Parallel-Tests)")
    serve_parser.add_argument("--port", type=int, default=8790)
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.set_defaults(func=command_serve)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
