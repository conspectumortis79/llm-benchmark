import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from check_helpers import refs_of as refs
from isolation import ROOT, isolate

TMP = isolate("llmbench-coding-")

PY_CHECKS = ROOT / "checks" / "python"
PHP_CHECKS = ROOT / "checks" / "php"
PHP = shutil.which("php")


def run_json(command):
    proc = subprocess.run(command, capture_output=True, text=True, timeout=300)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout.strip().splitlines()[-1])


def write(name, text):
    path = Path(TMP) / name
    path.write_text(text, encoding="utf-8")
    return path


def python_harness(script, candidate, *extra):
    return run_json([sys.executable, str(PY_CHECKS / script), str(candidate), *extra])


def php_harness(script, candidate, *extra):
    return run_json([PHP, str(PHP_CHECKS / script), str(candidate), *extra])


def python_static(path):
    return run_json([sys.executable, str(PY_CHECKS / "static_py.py"), str(path)])


def php_static(path):
    return run_json([PHP, str(PHP_CHECKS / "static_php.php"), str(path)])


def rules(report):
    return [(m["rule"], m["line"]) for m in report["messages"]]


def check_suites(harness, checks_dir, ext):
    sheet_ref = checks_dir / f"reference_sheet.{ext}"
    sheet_legacy = checks_dir / f"legacy_sheet.{ext}"
    phase1 = harness(f"test_{ext}_sheet.{ext}", sheet_ref, "1")
    phase2 = harness(f"test_{ext}_sheet.{ext}", sheet_ref, "2")
    assert phase1["passed"] == phase1["total"] == 14, phase1
    assert phase2["passed"] == phase2["total"] == 22, phase2
    debug_ref = harness(f"test_{ext}_debug.{ext}", sheet_ref)
    assert debug_ref["passed"] == debug_ref["total"] and len(debug_ref["bugs_fixed"]) == debug_ref["bugs_total"] == 6, debug_ref
    debug_legacy = harness(f"test_{ext}_debug.{ext}", sheet_legacy)
    assert debug_legacy["failures"] == ["cycle_indirect", "float_eq", "range_cycle"] and debug_legacy["bugs_fixed"] == [], debug_legacy
    for name in (f"reference_invoice.{ext}", f"legacy_invoice.{ext}"):
        report = harness(f"test_{ext}_refactor.{ext}", checks_dir / name)
        assert report["passed"] == report["total"] > 0, (name, report)


def check_python_suites():
    check_suites(python_harness, PY_CHECKS, "py")
    broken = write("broken.py", "x = (\n")
    report = python_harness("test_py_debug.py", broken)
    assert report["passed"] == 0 and report["total"] == 22 and report["bugs_fixed"] == [] and report["errors"], report
    print("PASS Python-Suites gegen Referenz und Legacy")


def check_python_static():
    clean = write("clean.py", (
        "from __future__ import annotations\n\n\n"
        "def build(deps: list[int]) -> list:\n"
        "    funcs = []\n"
        "    for dep in deps:\n"
        "        funcs.append(lambda d=dep: d + 1)\n"
        "    return funcs\n\n\n"
        "def make_counter() -> int:\n"
        "    count = 0\n\n"
        "    def inc() -> int:\n"
        "        nonlocal count\n"
        "        count += 1\n"
        "        return 1\n\n"
        "    return inc()\n"
    ))
    found = rules(python_static(clean))
    assert not [r for r in found if r[0] in ("unused-import", "late-binding", "unused-local")], found
    late = write("late.py", "def build(deps):\n    funcs = []\n    for dep in deps:\n        funcs.append(lambda: dep)\n    return funcs\n")
    assert ("late-binding", 4) in rules(python_static(late))
    unused = write("unused.py", "import os\n\n\ndef f():\n    value = 1\n    return 2\n")
    found = rules(python_static(unused))
    assert ("unused-import", 1) in found and ("unused-local", 5) in found, found
    aug = write("aug.py", "def f() -> int:\n    x = 1\n    x += 1\n    return 2\n")
    assert "unused-local" not in [r[0] for r in rules(python_static(aug))], rules(python_static(aug))
    syntax = write("syntax.py", "class Sheet:\n" + "".join(f"    def m{i}(self):\n        return {i}\n" for i in range(60)) + "    def broken(self) return 1\n")
    report = python_static(syntax)
    assert report["scores"]["static"] == 0 and report["totals"]["errors"] == 1, report["scores"]
    reference = python_static(PY_CHECKS / "reference_invoice.py")
    assert reference["scores"] == {"static": 100, "security": 100, "solid": 100}, reference["scores"]
    print("PASS Python-Statik ohne Fehlalarme")


def check_php_suites():
    check_suites(php_harness, PHP_CHECKS, "php")
    stringly = write("stringly.php", "<?php\nclass Sheet {\n    private array $v = [];\n    public function set(string $c, mixed $x): void { $this->v[strtoupper($c)] = $x; }\n    public function get(string $c): mixed { return (string) ($this->v[strtoupper($c)] ?? 0); }\n}\n")
    report = php_harness("test_php_sheet.php", stringly, "1")
    assert "plain" in report["failures"], report
    print("PASS PHP-Suites gegen Referenz und Legacy (numerische Strings werden nicht als Zahl akzeptiert)")


def check_php_static():
    solid = write("solid.php", (
        "<?php\n\ndeclare(strict_types=1);\n\n"
        "interface Rate\n{\n    public function rate(string $category): int;\n}\n\n"
        "final class Table implements Rate\n{\n"
        "    private static array $cache = [];\n\n"
        "    public function __construct(private readonly array $rates)\n    {\n    }\n\n"
        "    public function rate(string $category): int\n    {\n"
        "        $total = 0;\n"
        "        foreach ($this->rates as $rate) {\n"
        "            if ($rate > 1 && $rate < 9) { $total++; }\n"
        "            if ($rate > 2 || $rate < 8) { $total++; }\n"
        "            if ($rate > 3 && $rate < 7) { $total++; }\n"
        "            if ($rate > 4 || $rate < 6) { $total++; }\n"
        "        }\n"
        "        if (($unused = rand()) > 0) {\n            return $total;\n        }\n"
        "        return self::half($total);\n    }\n\n"
        "    private static function half(int $value): int\n    {\n        return intdiv($value, 2);\n    }\n}\n"
    ))
    report = php_static(solid)
    found = rules(report)
    assert ("static-state", 12) in found and len([r for r in found if r[0] == "static-state"]) == 1, found
    assert [r for r in found if r[0] == "complexity"] == [("complexity", 18)], found
    assert ("unused-local", 27) in found, found
    assert report["solid"]["typed_coverage"] == 1, report["solid"]
    method = write("method.php", "<?php\nclass Runner {\n    public function exec(string $cmd): void {\n        echo $cmd;\n    }\n}\n")
    assert not [r for r in rules(php_static(method)) if r[0].startswith("security/")], rules(php_static(method))
    shell = write("shell.php", "<?php\nexec('ls');\n")
    assert ("security/shell-exec", 2) in rules(php_static(shell)), rules(php_static(shell))
    variadic = write("variadic.php", "<?php\nfunction sum(int ...$nums): int {\n    return array_sum($nums);\n}\nfunction inc(int &$x): void {\n    $x++;\n}\n")
    assert php_static(variadic)["solid"]["typed_coverage"] == 1, php_static(variadic)["solid"]
    syntax = write("syntax.php", "<?php\nfunction f( {\n")
    assert php_static(syntax)["scores"]["static"] == 0
    reference = php_static(PHP_CHECKS / "reference_invoice.php")
    assert reference["scores"] == {"static": 100, "security": 100, "solid": 100}, (reference["scores"], rules(reference))
    print("PASS PHP-Statik ohne Fehlalarme")


def run_verifier(group, task_id, candidate):
    path = write(f"{group}-{task_id}.json", "```json\n" + json.dumps(candidate, ensure_ascii=False) + "\n```")
    return run_json([sys.executable, str(ROOT / "checks" / group / "verify.py"), task_id, str(path)])


def failed(report):
    return {c["name"] for c in report["checks"] if not c["ok"]}


def check_reasoning_stdout():
    temp_dir = Path(tempfile.gettempdir())
    before = set(temp_dir.glob("tmp*.py"))
    empty = run_verifier("reasoning", "r_stdout", {"steps": [], "answer": {"stdout": ""}})
    assert empty["passed"] == 0 and empty["total"] == 7, empty
    reference = run_verifier("reasoning", "r_stdout", refs("reasoning")["r_stdout"])
    assert reference["passed"] == reference["total"] == 7 and reference["process_passed"] == reference["process_total"] == 2, reference
    assert set(temp_dir.glob("tmp*.py")) == before
    print("PASS r_stdout ohne Gratis-Check und ohne Temp-Dateien")


def check_partial_credit():
    ref = copy.deepcopy(refs("hallucination")["h_abstain"])
    full = run_verifier("hallucination", "h_abstain", ref)
    item_id = next(k for k, v in ref["answer"]["items"].items() if v.get("value") is None)
    ref["answer"]["items"][item_id] = None
    report = run_verifier("hallucination", "h_abstain", ref)
    assert report["total"] == full["total"] and report["passed"] == full["total"] - 1, (report["passed"], full["total"])
    assert failed(report) == {f"present_{item_id}"}, failed(report)
    ref = copy.deepcopy(refs("instruct")["if_json"])
    del ref["answer"]["items"][0]["name"]
    report = run_verifier("instruct", "if_json", ref)
    assert failed(report) == {"item_schema_0", "names_exact"}, failed(report)
    ref = copy.deepcopy(refs("instruct")["if_json"])
    ref["answer"]["items"][0]["qty"] = "2"
    report = run_verifier("instruct", "if_json", ref)
    assert failed(report) == {"item_schema_0", "total_correct"}, failed(report)
    print("PASS fehlerhafte Einzel-Items kosten nur ihre eigenen Checks")


def check_banned_words():
    ref = copy.deepcopy(refs("texting")["t_rewrite"])
    ref["answer"]["text"] = ref["answer"]["text"].replace("Each guest arrives", "Every attendee arrives").replace("as confirmed by jo", "as they confirmed")
    report = run_verifier("texting", "t_rewrite", ref)
    assert "banned_hey" not in failed(report), failed(report)
    ref["answer"]["text"] = ref["answer"]["text"].replace("as they confirmed", "hey confirmed")
    assert "banned_hey" in failed(run_verifier("texting", "t_rewrite", ref))
    ref = copy.deepcopy(refs("texting")["t_lipogram"])
    ref["answer"]["text"] = ref["answer"]["text"] + " NOW!!!"
    assert "banned_!!!" in failed(run_verifier("texting", "t_lipogram", ref))
    ref = copy.deepcopy(refs("instruct")["if_json"])
    ref["answer"]["title"] = "Carefree quarterly order summary report"
    assert "banned_title_free" not in failed(run_verifier("instruct", "if_json", ref))
    ref["answer"]["title"] = "Free quarterly order summary report"
    assert "banned_title_free" in failed(run_verifier("instruct", "if_json", ref))
    print("PASS verbotene Wörter werden als ganze Wörter geprüft")


def main():
    if sys.version_info < (3, 10):
        raise SystemExit(f"Python >= 3.10 erforderlich (gefunden: {sys.version.split()[0]})")
    check_python_suites()
    check_python_static()
    if PHP:
        check_php_suites()
        check_php_static()
    else:
        print("SKIP PHP-Suites und PHP-Statik: kein php im PATH")
    check_reasoning_stdout()
    check_partial_credit()
    check_banned_words()
    print("Alle Coding- und Verifier-Tests bestanden.")


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
