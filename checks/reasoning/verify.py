import json
import re
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = json.loads((HERE / "fixtures.json").read_text())


def load_candidate(path):
    raw = Path(path).read_text()
    lines = raw.split("\n")
    variants = [
        raw,
        "\n".join(l for l in lines if not l.lstrip().startswith("#")),
        "\n".join(l.lstrip()[1:].lstrip() if l.lstrip().startswith("#") else l for l in lines),
    ]
    data = None
    last_err = None
    for variant in variants:
        try:
            data = json.loads(variant)
            break
        except ValueError as err:
            last_err = err
    if data is None:
        raise last_err
    if not isinstance(data, dict):
        raise ValueError("answer must be a JSON object")
    return data.get("steps") or [], data.get("answer")


def process_check(steps, required, recomputed):
    reported = {}
    for s in steps:
        if isinstance(s, dict) and "metric" in s:
            reported[s["metric"]] = s.get("value")
    ok = 0
    for key in required:
        if key in reported and str(reported[key]) == str(recomputed.get(key)):
            ok += 1
    return ok, len(required)


def verify_roster(answer, steps):
    f = FIX["roster"]
    a = (answer or {}).get("assignments") or {}
    checks = []
    for d in f["days"]:
        for s in f["shifts"]:
            checks.append((f"coverage_{d}_{s}", sum(1 for p in f["staff"] if (a.get(p) or {}).get(d) == s) >= f["min_per_shift"]))
    counts = {}
    consec = {}
    for p in f["staff"]:
        seq = [(a.get(p) or {}).get(d) for d in f["days"]]
        counts[p] = sum(1 for x in seq if x)
        run = mx = 0
        for x in seq:
            run = run + 1 if x else 0
            mx = max(mx, run)
        consec[p] = mx
        checks.append((f"max5_{p}", counts[p] <= f["max_shifts"]))
        checks.append((f"min3_{p}", counts[p] >= f["min_shifts"]))
        checks.append((f"consec_{p}", mx <= f["max_consecutive"]))
        checks.append((f"rest_{p}", all(not (seq[i] == "F" and seq[i - 1] == "S") for i in range(1, 7))))
    checks.append(("fairness", max(counts.values()) - min(counts.values()) <= f["fairness_spread"]))
    checks.append(("total_target", sum(counts.values()) == f["target_total"]))
    rec = {"total_shifts": sum(counts.values()), "max_staff_shifts": max(counts.values()), "min_staff_shifts": min(counts.values()), "max_consecutive_days": max(consec.values())}
    return checks, process_check(steps, list(rec), rec)


def verify_knapsack(answer, steps):
    f = FIX["knapsack"]
    sel = (answer or {}).get("selected") or []
    by_id = {i["id"]: i for i in f["items"]}
    valid = all(x in by_id for x in sel) and len(sel) == len(set(sel))
    weight = sum(by_id[x]["weight"] for x in sel if x in by_id)
    value = sum(by_id[x]["value"] for x in sel if x in by_id)
    conf = any(all(x in sel for x in c) for c in f["conflicts"])
    checks = [("items_valid", valid), ("weight_ok", weight <= f["capacity"]), ("conflicts_ok", not conf), ("optimum_reached", value == f["optimum"])]
    rec = {"total_weight": weight, "total_value": value, "item_count": len(sel)}
    return checks, process_check(steps, list(rec), rec)


def norm_val(v):
    return re.sub(r"[^a-z0-9]", "", str(v).lower())


def clue_ok(clue, grid):
    def house(attr, val):
        for h, attrs in grid.items():
            if norm_val((attrs or {}).get(attr)) == norm_val(val):
                return int(h)
        return None
    if clue[0] == "next":
        _, a, va, b, vb = clue
        ha, hb = house(a, va), house(b, vb)
        return ha is not None and hb is not None and abs(ha - hb) == 1
    if clue[0] == "left_of":
        _, a, va, b, vb = clue
        ha, hb = house(a, va), house(b, vb)
        return ha is not None and hb is not None and hb == ha + 1
    if clue[0] == "middle":
        _, a, va = clue
        return house(a, va) == 3
    if clue[0] == "first":
        _, a, va = clue
        return house(a, va) == 1
    a, va, b, vb = clue
    ha, hb = house(a, va), house(b, vb)
    return ha is not None and ha == hb


def verify_zebra(answer, steps):
    f = FIX["zebra"]
    grid = (answer or {}).get("grid") or {}
    checks = [(f"clue_{i}", clue_ok(c, grid)) for i, c in enumerate(f["clues"])]
    for attr in f["attrs"]:
        vals = [(grid.get(str(h)) or {}).get(attr) for h in f["houses"]]
        checks.append((f"complete_{attr}", all(vals) and len({norm_val(v) for v in vals}) == len(f["houses"])))
    checks.append(("houses_present", all(str(h) in grid for h in f["houses"])))
    satisfied = sum(1 for c in f["clues"] if clue_ok(c, grid))
    filled = sum(1 for h in f["houses"] if all((grid.get(str(h)) or {}).get(a) for a in f["attrs"]))
    rec = {"clues_satisfied": satisfied, "houses_filled": filled}
    return checks, process_check(steps, list(rec), rec)


def run_snippet(snippet):
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as fh:
        fh.write(snippet)
        path = fh.name
    proc = subprocess.run([sys.executable, "-I", path], capture_output=True, text=True, timeout=30)
    return proc.stdout, proc.returncode


def verify_stdout(answer, steps):
    f = FIX["stdout"]
    out, code = run_snippet(f["snippet"])
    want = f["expected_stdout"].strip().split("\n")
    got = ((answer or {}).get("stdout") or "").strip().split("\n")
    checks = [("exit_code", code == 0)]
    checks += [(f"line_{i}", i < len(got) and got[i] == w) for i, w in enumerate(want)]
    rec = {"line_count": len(out.strip().split("\n")), "exit_code": code}
    return checks, process_check(steps, list(rec), rec)


def verify_fraction(answer, steps):
    f = FIX["fraction"]
    raw = (answer or {}).get("fraction") or ""
    try:
        val = Fraction(raw)
        exact = val == Fraction(f["final"])
        reduced = "/" in raw and Fraction(raw).numerator == val.numerator and Fraction(raw).denominator == val.denominator and str(val) == raw.strip()
    except (ValueError, ZeroDivisionError):
        exact = reduced = False
    required = list(f["intermediates"])
    reported = {s.get("metric"): s.get("value") for s in steps if isinstance(s, dict)}
    checks = [("final_exact", exact), ("final_reduced", reduced), ("steps_present", all(k in reported for k in required))]
    ok = sum(1 for k in required if str(reported.get(k)) == f["intermediates"][k])
    return checks, (ok, len(required))


def verify_counterexample(answer, steps):
    f = FIX["counterexample"]
    ce = (answer or {}).get("counterexample") or {}
    nums, target = ce.get("nums"), ce.get("target")
    domain = isinstance(nums, list) and 3 <= len(nums) <= 8 and all(isinstance(x, int) for x in nums) and sorted(nums) == list(range(len(nums))) and isinstance(target, int) and target in nums
    actual = None
    runs = False
    if domain:
        ns = {}
        exec(f["function"], ns)
        try:
            actual = ns["search_rotated"](nums, target)
            runs = True
        except Exception:
            runs = False
    violated = runs and actual != nums.index(target)
    checks = [("domain_valid", domain), ("runs_ok", runs), ("invariant_violated", violated)]
    rec = {"output_value": actual}
    return checks, process_check(steps, list(rec), rec)


def verify_killer(answer, steps):
    f = FIX["killer"]
    grid = (answer or {}).get("grid") or []
    checks = []
    rows_ok = cols_ok = boxes_ok = 0
    for r in range(9):
        ok = len(grid) == 9 and len(grid[r]) == 9 and sorted(grid[r]) == list(range(1, 10))
        rows_ok += ok
        checks.append((f"row_{r}", ok))
    for c in range(9):
        ok = len(grid) == 9 and all(len(row) == 9 for row in grid) and sorted(grid[r][c] for r in range(9)) == list(range(1, 10))
        cols_ok += ok
        checks.append((f"col_{c}", ok))
    for br in range(3):
        for bc in range(3):
            vals = [grid[br * 3 + i][bc * 3 + j] for i in range(3) for j in range(3)] if len(grid) == 9 and all(len(row) == 9 for row in grid) else []
            ok = sorted(vals) == list(range(1, 10))
            boxes_ok += ok
            checks.append((f"box_{br}{bc}", ok))
    cages_ok = 0
    for i, cage in enumerate(f["cages"]):
        vals = [grid[r][c] for r, c in cage["cells"]] if len(grid) == 9 and all(len(row) == 9 for row in grid) else []
        sum_ok = sum(vals) == cage["sum"]
        cages_ok += sum_ok
        checks.append((f"cage_sum_{i}", sum_ok))
    for i, g in enumerate(f["givens"]):
        checks.append((f"given_{i}", len(grid) == 9 and len(grid[g["r"]]) == 9 and grid[g["r"]][g["c"]] == g["v"]))
    rec = {"rows_valid": rows_ok, "cols_valid": cols_ok, "boxes_valid": boxes_ok, "cages_ok": cages_ok}
    return checks, process_check(steps, list(rec), rec)


def verify_permanent(answer, steps):
    f = FIX["permanent"]
    a = answer or {}
    count = a.get("count")
    checks = [("count_integer", isinstance(count, int)), ("count_exact", count == f["permanent"])]
    subs = a.get("sub_counts") or {}
    for key, val in f["sub_counts"].items():
        checks.append((f"sub_{key}", subs.get(key) == val))
    rec = {f"prefix_{k}": f["prefixes"][k - 1] for k in range(1, len(f["prefixes"]) + 1)}
    return checks, process_check(steps, list(rec), rec)


VERIFIERS = {
    "r_roster": verify_roster,
    "r_knapsack": verify_knapsack,
    "r_zebra": verify_zebra,
    "r_stdout": verify_stdout,
    "r_fraction": verify_fraction,
    "r_counterexample": verify_counterexample,
    "r_killer": verify_killer,
    "r_permanent": verify_permanent,
}


def main():
    task_id, candidate = sys.argv[1], sys.argv[2]
    try:
        steps, answer = load_candidate(candidate)
        checks, (pok, ptot) = VERIFIERS[task_id](answer, steps)
    except Exception as err:
        print(json.dumps({"passed": 0, "total": 1, "failures": ["parse"], "errors": [str(err)[:300]], "process_passed": 0, "process_total": 1}))
        return
    failures = [name for name, ok in checks if not ok]
    print(json.dumps({
        "passed": sum(1 for _, ok in checks if ok),
        "total": len(checks),
        "failures": failures,
        "errors": [],
        "process_passed": pok,
        "process_total": ptot,
    }))


if __name__ == "__main__":
    main()