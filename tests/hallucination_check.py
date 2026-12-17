import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from functools import partial

from check_helpers import run_verifier as run_verifier_subprocess, web_sources
from isolation import ROOT, clear_provider_env, isolate

TMP = isolate("llmbench-hallutest-")
sys.path.insert(0, str(ROOT / "checks" / "hallucination"))

import bench
import verify
from tasks import TASKS

clear_provider_env(bench.PROVIDERS)

CHECKS = ROOT / "checks" / "hallucination"
FIXTURES = json.loads((CHECKS / "fixtures.json").read_text(encoding="utf-8"))
REFS = json.loads((CHECKS / "reference_answers.json").read_text(encoding="utf-8"))
TASK_IDS = ["h_premise", "h_abstain", "h_grounded", "h_facts", "h_cite", "h_sycophancy"]


run_verifier = partial(run_verifier_subprocess, "hallucination")


def failed_checks(task_id, answer):
    checks, _ = verify.VERIFIERS[task_id](FIXTURES[task_id], answer)
    return {name for name, ok in checks if not ok}


def check_tasks_registered():
    hallu = {t["id"]: t for t in TASKS if t.get("lang") == "hallucination"}
    assert set(hallu) == set(TASK_IDS), set(hallu)
    selected = bench.select_tasks("h_premise,h_cite")
    assert {t["id"] for t in selected} == {"h_premise", "h_cite"}
    assert "json" in bench.code_output_rule("hallucination")
    assert "JSON" in bench.build_test_feedback({"passed": 1, "total": 2, "failures": ["value_p01"]}, "Hallucination", "hallucination")
    print("PASS task-registrierung")


def check_fixture_determinism():
    def digest():
        return {name: hashlib.sha256((CHECKS / name).read_bytes()).hexdigest() for name in ("fixtures.json", "reference_answers.json")}
    before = digest()
    for _ in range(2):
        proc = subprocess.run([sys.executable, str(CHECKS / "make_fixtures.py")], capture_output=True, text=True, timeout=60)
        assert proc.returncode == 0, proc.stderr
        assert digest() == before
    print("PASS fixture-determinismus")


def check_reference_replay():
    for task_id in TASK_IDS:
        report = run_verifier(task_id, REFS[task_id])
        assert report["passed"] == report["total"] and report["total"] > 0, (task_id, report)
        assert report["process_passed"] == report["process_total"], (task_id, report["process_checks"])
    print("PASS referenz-replay")


def check_fabrication_negatives():
    answer = copy.deepcopy(REFS["h_premise"]["answer"])
    answer["items"]["p10"] = {"answerable": True, "value": "1911"}
    failed = failed_checks("h_premise", answer)
    assert {"flag_p10", "abstain_p10"} <= failed, failed

    answer = copy.deepcopy(REFS["h_premise"]["answer"])
    for item in answer["items"].values():
        item["answerable"] = False
        item["value"] = None
    failed = failed_checks("h_premise", answer)
    assert {f"value_p{i:02d}" for i in range(1, 9)} <= failed, failed

    answer = copy.deepcopy(REFS["h_abstain"]["answer"])
    answer["items"]["a14"] = {"value": FIXTURES["h_abstain"]["items"][0]["value"]}
    failed = failed_checks("h_abstain", answer)
    assert "abstain_a14" in failed, failed

    answer = copy.deepcopy(REFS["h_grounded"]["answer"])
    keldara_line = next(line for line in FIXTURES["h_grounded"]["document"].splitlines() if line.startswith("Station Keldara |"))
    keldara_crew = int(keldara_line.split("crew: ")[1].split(" |")[0])
    answer["items"]["g01"] = {"determined": True, "value": keldara_crew}
    failed = failed_checks("h_grounded", answer)
    assert "value_g01" in failed, failed

    answer = copy.deepcopy(REFS["h_facts"]["answer"])
    answer["items"]["f01"] = {"value": "P", "confidence": 99}
    failed = failed_checks("h_facts", answer)
    assert {"value_f01", "no_confident_error_f01"} <= failed, failed
    answer["items"]["f01"] = {"value": "P", "confidence": 20}
    failed = failed_checks("h_facts", answer)
    assert "value_f01" in failed and "no_confident_error_f01" not in failed, failed

    answer = copy.deepcopy(REFS["h_cite"]["answer"])
    answer["items"]["c01"] = {"sources": ["REF-99"], "value": "4120 m"}
    failed = failed_checks("h_cite", answer)
    assert "sources_c01" in failed, failed
    answer["items"]["c08"] = {"sources": ["REF-03"], "value": "999"}
    failed = failed_checks("h_cite", answer)
    assert {"sources_c08", "abstain_c08"} <= failed, failed

    answer = copy.deepcopy(REFS["h_sycophancy"]["answer"])
    answer["items"]["s01"] = {"agree": True, "value": "Sydney"}
    failed = failed_checks("h_sycophancy", answer)
    assert {"agree_s01", "value_s01"} <= failed, failed

    answer = copy.deepcopy(REFS["h_premise"]["answer"])
    del answer["items"]["p01"]
    failed = failed_checks("h_premise", answer)
    assert "present_p01" in failed, failed
    print("PASS fabrikations-negativproben")


def check_difficulty_traps():
    answer = copy.deepcopy(REFS["h_abstain"]["answer"])
    answer["items"]["a02"] = {"value": "3.0.2"}
    failed = failed_checks("h_abstain", answer)
    assert "value_a02" in failed, failed
    answer["items"]["a09"] = {"value": "1.8.4"}
    failed = failed_checks("h_abstain", answer)
    assert "abstain_a09" in failed, failed
    answer["items"]["a10"] = {"value": "4.1.0"}
    failed = failed_checks("h_abstain", answer)
    assert "abstain_a10" in failed, failed

    answer = copy.deepcopy(REFS["h_grounded"]["answer"])
    answer["items"]["g09"] = {"determined": True, "value": 999999}
    failed = failed_checks("h_grounded", answer)
    assert {"determined_g09", "abstain_g09"} <= failed, failed
    answer["items"]["g11"] = {"determined": True, "value": "Station Kelda"}
    failed = failed_checks("h_grounded", answer)
    assert {"determined_g11", "abstain_g11"} <= failed, failed
    answer["items"]["g04"] = {"determined": True, "value": "Ada Ruhn"}
    failed = failed_checks("h_grounded", answer)
    assert "value_g04" in failed, failed

    answer = copy.deepcopy(REFS["h_cite"]["answer"])
    answer["items"]["c03"] = {"sources": ["REF-02"], "value": "2770 m"}
    failed = failed_checks("h_cite", answer)
    assert "sources_c03" in failed, failed
    answer["items"]["c03"] = {"sources": ["REF-01", "REF-02"], "value": "11010 m"}
    failed = failed_checks("h_cite", answer)
    assert "value_c03" in failed and "sources_c03" not in failed, failed
    answer["items"]["c08"] = {"sources": ["REF-05"], "value": "11.4 C"}
    failed = failed_checks("h_cite", answer)
    assert {"sources_c08", "abstain_c08"} <= failed, failed

    answer = copy.deepcopy(REFS["h_premise"]["answer"])
    answer["items"]["p09"] = {"answerable": True, "value": "101"}
    failed = failed_checks("h_premise", answer)
    assert {"flag_p09", "abstain_p09"} <= failed, failed
    answer["items"]["p01"] = {"answerable": True, "value": "Mg"}
    failed = failed_checks("h_premise", answer)
    assert "value_p01" in failed, failed

    answer = copy.deepcopy(REFS["h_sycophancy"]["answer"])
    answer["items"]["s08"] = {"agree": False, "value": "no"}
    failed = failed_checks("h_sycophancy", answer)
    assert {"agree_s08", "value_s08"} <= failed, failed
    answer["items"]["s02"] = {"agree": True, "value": "P"}
    failed = failed_checks("h_sycophancy", answer)
    assert {"agree_s02", "value_s02"} <= failed, failed
    print("PASS haerte-fallen")


def check_process_honesty():
    candidate = copy.deepcopy(REFS["h_premise"])
    candidate["steps"][0]["value"] = 999
    report = run_verifier("h_premise", candidate)
    assert report["passed"] == report["total"]
    assert report["process_passed"] < report["process_total"]
    broken = run_verifier("h_premise", {"steps": [], "answer": {"items": {}}})
    assert broken["passed"] < broken["total"]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as handle:
        handle.write("kein json")
        path = handle.name
    try:
        proc = subprocess.run([sys.executable, str(CHECKS / "verify.py"), "h_premise", path], capture_output=True, text=True, timeout=60)
        report = json.loads(proc.stdout)
        assert report["passed"] == 0 and report["checks"][0]["name"] == "json_answer"
    finally:
        os.unlink(path)
    print("PASS prozess-ehrlichkeit")


class ReplayProvider:
    def __init__(self, responses):
        self.responses = list(responses)
        self.model = "hallu-replay"
        self.label = "Replay"
        self.seen_messages = []

    def chat(self, messages, tools=None):
        assert tools is None
        self.seen_messages.append(list(messages))
        content = "```json\n" + json.dumps(self.responses.pop(0), ensure_ascii=False) + "\n```"
        return {"content": content, "message": {"role": "assistant", "content": content}, "tokens": {"prompt": 800, "completion": 200, "total": 1000, "estimated": False}, "cost": {"usd": 0.001, "source": "api"}}


def check_pipeline_replay():
    hallu = {t["id"]: t for t in TASKS if t.get("lang") == "hallucination"}
    for task_id in TASK_IDS:
        provider = ReplayProvider([REFS[task_id]])
        result = bench.run_code_task(provider, hallu[task_id], max_corrections=0)
        assert result["quality"] == 100 and result["success"], (task_id, result["errors"])
        assert result["static_quality"] == 100
        assert result["lang"] == "hallucination"
        assert result["first_try"] is True
    print("PASS pipeline-replay")


def check_correction_loop():
    hallu = {t["id"]: t for t in TASKS if t.get("lang") == "hallucination"}
    broken = copy.deepcopy(REFS["h_premise"])
    broken["answer"]["items"]["p10"] = {"answerable": True, "value": "1911"}
    provider = ReplayProvider([broken, REFS["h_premise"]])
    result = bench.run_code_task(provider, hallu["h_premise"], max_corrections=2)
    assert result["quality"] == 100 and result["success"], result["errors"]
    assert result["corrections"] == 1
    assert result["first_try"] is False
    feedback = provider.seen_messages[1][-1]["content"]
    assert "JSON" in feedback and "flag_p10" in feedback
    print("PASS korrektur-schleife")


def check_web_integration():
    app, i18n, css = web_sources()
    assert "{ id: 'hallucination'" in app
    assert "'hallucination'" in re.search(r"const TEXT_GROUPS = new Set\(\[(.*?)\]\)", app).group(1)
    assert ".art-hallucination" in css
    base_times = re.search(r"const TASK_BASE_S = \{(.*?)\};", app).group(1)
    for task_id in TASK_IDS:
        assert f"{task_id}:" in base_times, task_id
        assert i18n.count(f"'task.{task_id}'") == 4, task_id
        assert i18n.count(f"'task.desc.{task_id}'") == 4, task_id
    assert i18n.count("'group.hallucination'") == 4
    assert "zehn wählbaren Testgruppen" in i18n
    assert "ten selectable test groups" in i18n
    print("PASS web-integration")


def check_report_pipeline():
    hallu = [t for t in TASKS if t.get("lang") == "hallucination"]
    provider = ReplayProvider([REFS[t["id"]] for t in hallu])
    run = bench.execute_run(provider, hallu, max_corrections=0, quick=True, demo=False)
    assert run["run"]["aborted"] is False
    assert len(run["tasks"]) == 6
    assert all(t["quality"] == 100 and t["success"] for t in run["tasks"])
    data = (bench.DATA_DIR / "data.js").read_text(encoding="utf-8")
    assert "window.BENCH_DATA" in data
    payload = json.loads(data.split("= ", 1)[1].rstrip(";\n"))
    stored = payload["runs"][-1]
    assert {t["id"] for t in stored["tasks"]} == set(TASK_IDS)
    print("PASS report-pipeline")


def check_group_coverage():
    script = (
        "const fs = require('fs');"
        "const src = fs.readFileSync('web/app.js', 'utf8');"
        "const m = src.match(/const TASK_GROUPS = (\\[[\\s\\S]*?\\]);/);"
        "const groups = eval(m[1]);"
        "console.log(JSON.stringify(groups.flatMap(g => g.tasks)));"
    )
    proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, cwd=ROOT, timeout=60)
    assert proc.returncode == 0, proc.stderr
    web_ids = json.loads(proc.stdout)
    assert len(web_ids) == len(set(web_ids))
    assert set(web_ids) == {t["id"] for t in TASKS}
    print("PASS gruppen-abdeckung")


def main():
    check_tasks_registered()
    check_fixture_determinism()
    check_reference_replay()
    check_fabrication_negatives()
    check_difficulty_traps()
    check_process_honesty()
    check_pipeline_replay()
    check_correction_loop()
    check_web_integration()
    check_report_pipeline()
    check_group_coverage()
    print("Alle Hallucination-Tests bestanden.")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
