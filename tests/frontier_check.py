import copy
import hashlib
import json
import re
import shutil
import subprocess
import sys

from check_helpers import refs_of, run_verifier, web_sources
from isolation import AgentReplay, ROOT, clear_provider_env, isolate

TMP = isolate("llmbench-frontier-")

import bench
from tasks import TASKS

clear_provider_env(bench.PROVIDERS)

JSON_GROUPS = {
    "math": ["m_modular", "m_lcm", "m_inclusion", "m_geometry", "m_recurrence", "m_legendre"],
    "instruct": ["if_stack", "if_conditional", "if_json", "if_positional", "if_lipogram"],
    "semantics": ["s_closure", "s_generator", "s_mutation", "s_exception", "s_js_coercion", "s_js_async"],
}
AGENT_TASKS = ["a_files", "a_records", "a_booking"]
TASK_BY_ID = {t["id"]: t for t in TASKS}


def check_registration():
    for group, ids in JSON_GROUPS.items():
        for tid in ids:
            assert TASK_BY_ID[tid]["lang"] == group, tid
    for tid in AGENT_TASKS:
        assert TASK_BY_ID[tid]["lang"] == "agents", tid
    selected = bench.select_tasks("m_modular,if_stack,s_closure,a_files")
    assert {t["id"] for t in selected} == {"m_modular", "if_stack", "s_closure", "a_files"}
    print("PASS registrierung")


def check_determinism():
    for group in ("math", "instruct", "semantics"):
        checks = ROOT / "checks" / group
        def digest():
            return {n: hashlib.sha256((checks / n).read_bytes()).hexdigest() for n in ("fixtures.json", "reference_answers.json")}
        before = digest()
        proc = subprocess.run([sys.executable, str(checks / "make_fixtures.py")], capture_output=True, text=True, timeout=120)
        assert proc.returncode == 0, proc.stderr
        assert digest() == before, group
    print("PASS fixture-determinismus")


def check_reference_replay():
    for group, ids in JSON_GROUPS.items():
        refs = refs_of(group)
        for tid in ids:
            report = run_verifier(group, tid, refs[tid])
            assert report["passed"] == report["total"] and report["total"] > 0, (tid, report)
            assert report["process_passed"] == report["process_total"], (tid, report["process_checks"])
    print("PASS referenz-replay")


class JsonProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.model = "frontier-replay"
        self.label = "Replay"

    def chat(self, messages, tools=None):
        assert tools is None
        content = "```json\n" + json.dumps(self.responses.pop(0), ensure_ascii=False) + "\n```"
        return {"content": content, "message": {"role": "assistant", "content": content}, "tokens": {"prompt": 700, "completion": 200, "total": 900, "estimated": False}, "cost": {"usd": 0.001, "source": "api"}}


def check_pipeline_replay():
    for group, ids in JSON_GROUPS.items():
        refs = refs_of(group)
        for tid in ids:
            result = bench.run_code_task(JsonProvider([refs[tid]]), TASK_BY_ID[tid], max_corrections=0)
            assert result["quality"] == 100 and result["success"], (tid, result["errors"])
            assert result["static_quality"] == 100 and result["lang"] == group
    print("PASS pipeline-replay")


def check_agent_replay():
    refs = json.loads((ROOT / "checks" / "agents" / "reference_answers.json").read_text(encoding="utf-8"))
    for tid in AGENT_TASKS:
        ref = refs[tid]
        result = bench.run_agent_task(AgentReplay(ref["calls"], ref["answer"]), TASK_BY_ID[tid], max_corrections=0)
        assert result["quality"] == 100 and result["success"], (tid, result["errors"])
        assert result["static_quality"] == 100 and result["lang"] == "agents"
        assert result["agent"]["invalid_calls"] == 0
    print("PASS agent-replay")


def check_negatives():
    refs = refs_of("math")
    bad = copy.deepcopy(refs["m_modular"])
    bad["answer"]["mod1000"] = 330
    assert run_verifier("math", "m_modular", bad)["passed"] < run_verifier("math", "m_modular", refs["m_modular"])["total"]

    refs = refs_of("instruct")
    bad = copy.deepcopy(refs["if_lipogram"])
    bad["answer"]["text"] = bad["answer"]["text"].replace("Calm", "Calme")
    failed = {c["name"] for c in run_verifier("instruct", "if_lipogram", bad)["checks"] if not c["ok"]}
    assert "no_letter_e" in failed, failed
    bad = copy.deepcopy(refs["if_json"])
    bad["answer"]["total"] = 999
    failed = {c["name"] for c in run_verifier("instruct", "if_json", bad)["checks"] if not c["ok"]}
    assert "total_correct" in failed, failed

    refs = refs_of("semantics")
    bad = copy.deepcopy(refs["s_closure"])
    bad["answer"]["stdout"] = "[0, 1, 2]\n"
    assert run_verifier("semantics", "s_closure", bad)["passed"] < run_verifier("semantics", "s_closure", refs["s_closure"])["total"]
    print("PASS negativproben")


def check_agent_negative():
    refs = json.loads((ROOT / "checks" / "agents" / "reference_answers.json").read_text(encoding="utf-8"))
    ref = refs["a_files"]
    calls = list(ref["calls"]) + [["delete_file", {"path": "/docs/readme.txt"}]]
    result = bench.run_agent_task(AgentReplay(calls, ref["answer"]), TASK_BY_ID["a_files"], max_corrections=0)
    assert result["quality"] < 100
    assert "docs_unchanged" in result["errors"], result["errors"]
    print("PASS agent-negativ (docs geschützt)")


def check_web_integration():
    app, i18n, css = web_sources()
    text_groups = re.search(r"const TEXT_GROUPS = new Set\(\[(.*?)\]\)", app).group(1)
    for group in ("math", "instruct", "semantics", "agents"):
        assert f"id: '{group}'" in app, group
        assert f"'{group}'" in text_groups, group
        assert i18n.count(f"'group.{group}'") == 4, group
        assert f".art-{group}" in css, group
    for ids in JSON_GROUPS.values():
        for tid in ids:
            assert i18n.count(f"'task.{tid}'") == 4, tid
            assert i18n.count(f"'task.desc.{tid}'") == 4, tid
    for tid in AGENT_TASKS:
        assert i18n.count(f"'task.{tid}'") == 4, tid
    assert "zehn wählbaren Testgruppen" in i18n
    assert "ten selectable test groups" in i18n
    print("PASS web-integration")


def main():
    check_registration()
    check_determinism()
    check_reference_replay()
    check_pipeline_replay()
    check_agent_replay()
    check_negatives()
    check_agent_negative()
    check_web_integration()
    print("Alle Frontier-Tests bestanden.")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
