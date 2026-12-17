import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXTRA_ENV = ("OPENROUTER_BASE_URL", "OPENAI_API_KEY", "OPENAI_BASE_URL")


def isolate(prefix):
    tmp = tempfile.mkdtemp(prefix=prefix)
    os.environ["LLMBENCH_DATA_DIR"] = tmp
    os.environ["LLMBENCH_SHOTS_DIR"] = tmp + "/shots"
    sys.path.insert(0, str(ROOT))
    return tmp


def clear_provider_env(providers):
    names = [name for spec in providers.values() for name in spec["env_keys"]]
    for name in names + list(EXTRA_ENV):
        os.environ.pop(name, None)


def call_api(base, method, path, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(base + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return response.status, json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


class AgentReplay:
    def __init__(self, calls, answer, model="agent-replay"):
        self.pending = list(calls)
        self.answer = answer
        self.model = model
        self.label = "Replay"

    def chat(self, messages, tools=None):
        assert tools, "Agent-Loop muss Tools senden"
        if self.pending:
            tool, args = self.pending.pop(0)
            message = {"role": "assistant", "content": None, "tool_calls": [{"id": f"call_{len(self.pending)}", "type": "function", "function": {"name": tool, "arguments": json.dumps(args)}}]}
            content = ""
        else:
            content = "```json\n" + json.dumps(self.answer, ensure_ascii=False) + "\n```"
            message = {"role": "assistant", "content": content}
        return {"content": content, "message": message, "tokens": {"prompt": 100, "completion": 20, "total": 120, "estimated": False}, "cost": {"usd": 0.001, "source": "api"}}
