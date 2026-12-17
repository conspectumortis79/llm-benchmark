import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from verify_common import load_fixtures, process_by_metric, run_step_verifiers

FIX = load_fixtures(__file__)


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
    return checks, process_by_metric(steps, list(rec), rec)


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
    return checks, process_by_metric(steps, list(rec), rec)


def verify_stdout(answer, steps):
    f = FIX["stdout"]
    want = f["expected_stdout"].strip().split("\n")
    got = ((answer or {}).get("stdout") or "").strip().split("\n")
    checks = [("stdout_exact", got == want)]
    checks += [(f"line_{i}", i < len(got) and got[i] == w) for i, w in enumerate(want)]
    rec = {"line_count": len(want), "exit_code": f["exit_code"]}
    return checks, process_by_metric(steps, list(rec), rec)


def verify_counterexample(answer, steps):
    f = FIX["counterexample"]
    ce = (answer or {}).get("counterexample") or {}
    nums, target = ce.get("nums"), ce.get("target")
    is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
    domain = isinstance(nums, list) and 3 <= len(nums) <= 8 and all(is_int(x) for x in nums) and sorted(nums) == list(range(len(nums))) and is_int(target) and target in nums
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
    return checks, process_by_metric(steps, list(rec), rec)


def verify_killer(answer, steps):
    f = FIX["killer"]
    grid = (answer or {}).get("grid") or []
    is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
    grid_ok = isinstance(grid, list) and len(grid) == 9 and all(
        isinstance(row, list) and len(row) == 9 and all(is_int(value) for value in row)
        for row in grid
    )
    checks = []
    rows_ok = cols_ok = boxes_ok = 0
    for r in range(9):
        ok = grid_ok and sorted(grid[r]) == list(range(1, 10))
        rows_ok += ok
        checks.append((f"row_{r}", ok))
    for c in range(9):
        ok = grid_ok and sorted(grid[r][c] for r in range(9)) == list(range(1, 10))
        cols_ok += ok
        checks.append((f"col_{c}", ok))
    for br in range(3):
        for bc in range(3):
            vals = [grid[br * 3 + i][bc * 3 + j] for i in range(3) for j in range(3)] if grid_ok else []
            ok = grid_ok and sorted(vals) == list(range(1, 10))
            boxes_ok += ok
            checks.append((f"box_{br}{bc}", ok))
    cages_ok = 0
    for i, cage in enumerate(f["cages"]):
        vals = [grid[r][c] for r, c in cage["cells"]] if grid_ok else []
        sum_ok = grid_ok and sum(vals) == cage["sum"]
        cages_ok += sum_ok
        checks.append((f"cage_sum_{i}", sum_ok))
    for i, g in enumerate(f["givens"]):
        checks.append((f"given_{i}", grid_ok and grid[g["r"]][g["c"]] == g["v"]))
    rec = {"rows_valid": rows_ok, "cols_valid": cols_ok, "boxes_valid": boxes_ok, "cages_ok": cages_ok}
    return checks, process_by_metric(steps, list(rec), rec)


def verify_permanent(answer, steps):
    f = FIX["permanent"]
    a = answer or {}
    count = a.get("count")
    is_int = lambda value: isinstance(value, int) and not isinstance(value, bool)
    checks = [("count_integer", is_int(count)), ("count_exact", is_int(count) and count == f["permanent"])]
    subs = a.get("sub_counts") or {}
    for key, val in f["sub_counts"].items():
        got = subs.get(key)
        checks.append((f"sub_{key}", is_int(got) and got == val))
    rec = {f"prefix_{k}": f["prefixes"][k - 1] for k in range(1, len(f["prefixes"]) + 1)}
    return checks, process_by_metric(steps, list(rec), rec)


VERIFIERS = {
    "r_roster": verify_roster,
    "r_knapsack": verify_knapsack,
    "r_stdout": verify_stdout,
    "r_counterexample": verify_counterexample,
    "r_killer": verify_killer,
    "r_permanent": verify_permanent,
}


if __name__ == "__main__":
    run_step_verifiers(VERIFIERS)
