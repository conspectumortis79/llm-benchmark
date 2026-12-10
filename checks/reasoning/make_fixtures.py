import itertools
import json
import random
import subprocess
import sys
import tempfile
from fractions import Fraction
from pathlib import Path

OUT = Path(__file__).resolve().parent
random.seed(20261206)

fixtures = {}
references = {}

staff = [f"S{i}" for i in range(1, 9)]
days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
shifts = ["F", "S"]


def roster_ok(a):
    for d in days:
        for s in shifts:
            if sum(1 for p in staff if a[p].get(d) == s) < 2:
                return False
    for p in staff:
        seq = [a[p].get(d) for d in days]
        n = sum(1 for x in seq if x)
        if n > 5 or n < 3:
            return False
        run = 0
        for x in seq:
            run = run + 1 if x else 0
            if run > 3:
                return False
        for i in range(1, 7):
            if seq[i] == "F" and seq[i - 1] == "S":
                return False
    counts = [sum(1 for x in a[p].values() if x) for p in staff]
    if max(counts) - min(counts) > 1:
        return False
    if sum(counts) != 28:
        return False
    return True


def solve_roster():
    a = {p: {} for p in staff}
    slots = [(d, s) for d in days for s in shifts]

    def bt(i):
        if i == len(slots):
            return roster_ok(a)
        d, s = slots[i]
        for combo in itertools.combinations(staff, 2):
            if any(a[p].get(d) for p in combo):
                continue
            for p in combo:
                a[p][d] = s
            if partial_ok(a, d):
                if bt(i + 1):
                    return True
            for p in combo:
                del a[p][d]
        return False

    def partial_ok(a, upto):
        idx = days.index(upto)
        for p in staff:
            seq = [a[p].get(d) for d in days[: idx + 1]]
            n = sum(1 for x in seq if x)
            if n > 5:
                return False
            run = 0
            for x in seq:
                run = run + 1 if x else 0
                if run > 3:
                    return False
            for i in range(1, len(seq)):
                if seq[i] == "F" and seq[i - 1] == "S":
                    return False
        return True

    if not bt(0):
        raise SystemExit("roster unsolvable")
    return a


roster = solve_roster()
fixtures["roster"] = {"staff": staff, "days": days, "shifts": shifts, "min_per_shift": 2, "max_shifts": 5, "min_shifts": 3, "max_consecutive": 3, "target_total": 28, "fairness_spread": 1}
references["r_roster"] = {"steps": [{"metric": "total_shifts", "value": 28}, {"metric": "max_staff_shifts", "value": max(sum(1 for x in roster[p].values() if x) for p in staff)}, {"metric": "min_staff_shifts", "value": min(sum(1 for x in roster[p].values() if x) for p in staff)}, {"metric": "max_consecutive_days", "value": 3}], "answer": {"assignments": roster}}

items = []
for i in range(1, 25):
    items.append({"id": f"I{i:02d}", "weight": random.randint(4, 24), "value": random.randint(5, 40)})
capacity = 100
conflicts = [["I03", "I07"], ["I11", "I16"], ["I05", "I20"]]


def knap_optimum():
    best = [0, None]
    n = len(items)
    suffix = [0] * (n + 1)
    for i in range(n - 1, -1, -1):
        suffix[i] = suffix[i + 1] + items[i]["value"]

    def bt(i, w, v, chosen):
        if v + suffix[i] <= best[0]:
            return
        if i == n:
            if v > best[0]:
                best[0] = v
                best[1] = chosen[:]
            return
        it = items[i]
        if w + it["weight"] <= capacity and not any(it["id"] in c and any(x in chosen for x in c if x != it["id"]) for c in conflicts):
            bt(i + 1, w + it["weight"], v + it["value"], chosen + [it["id"]])
        bt(i + 1, w, v, chosen)

    bt(0, 0, 0, [])
    return best


opt_val, opt_sel = knap_optimum()
fixtures["knapsack"] = {"items": items, "capacity": capacity, "conflicts": conflicts, "optimum": opt_val}
tw = sum(it["weight"] for it in items if it["id"] in opt_sel)
references["r_knapsack"] = {"steps": [{"metric": "total_weight", "value": tw}, {"metric": "total_value", "value": opt_val}, {"metric": "item_count", "value": len(opt_sel)}], "answer": {"selected": opt_sel}}

houses = [1, 2, 3, 4, 5]
solution = {
    1: {"color": "yellow", "nation": "norwegian", "drink": "water", "smoke": "dunhill", "pet": "cats"},
    2: {"color": "blue", "nation": "dane", "drink": "tea", "smoke": "blend", "pet": "horses"},
    3: {"color": "red", "nation": "brit", "drink": "milk", "smoke": "pallmall", "pet": "birds"},
    4: {"color": "green", "nation": "german", "drink": "coffee", "smoke": "prince", "pet": "fish"},
    5: {"color": "white", "nation": "swede", "drink": "beer", "smoke": "bluemaster", "pet": "dogs"},
}
clues = [
    ("nation", "brit", "color", "red"),
    ("nation", "swede", "pet", "dogs"),
    ("nation", "dane", "drink", "tea"),
    ("color", "green", "drink", "coffee"),
    ("smoke", "pallmall", "pet", "birds"),
    ("color", "yellow", "smoke", "dunhill"),
    ("nation", "german", "smoke", "prince"),
    ("smoke", "bluemaster", "drink", "beer"),
]
clues += [
    ("next", "smoke", "blend", "pet", "cats"),
    ("next", "smoke", "dunhill", "pet", "horses"),
    ("next", "nation", "norwegian", "color", "blue"),
    ("next", "smoke", "blend", "drink", "water"),
]
clues += [
    ("left_of", "color", "green", "color", "white"),
    ("middle", "drink", "milk"),
    ("first", "nation", "norwegian"),
]
extra = [
    ("nation", "norwegian", "drink", "water"),
    ("color", "green", "nation", "german"),
    ("pet", "fish", "smoke", "prince"),
    ("drink", "beer", "nation", "swede"),
    ("color", "white", "pet", "dogs"),
    ("smoke", "blend", "nation", "dane"),
]
fixtures["zebra"] = {"houses": houses, "attrs": ["color", "nation", "drink", "smoke", "pet"], "clues": clues + extra}
references["r_zebra"] = {"steps": [{"metric": "clues_satisfied", "value": len(clues + extra)}, {"metric": "houses_filled", "value": 5}], "answer": {"grid": {str(h): solution[h] for h in houses}}}

snippet = '''import sys
from functools import lru_cache

memo = {}
def f(n):
    if n in memo:
        return memo[n]
    if n <= 1:
        r = n
    else:
        r = f(n - 1) + f(n - 2)
    memo[n] = r
    return r

def g(xs):
    acc = []
    for x in xs:
        acc.append(x * len(acc))
    return acc

data = [1, 2, 3, 4]
out = g(data)
print("A", out)
print("B", f(10))
memo[2] = 99
print("C", f(6))
t = 0.1 + 0.2
print("D", t == 0.3, round(t, 2))
def h():
    yield 1
    yield 2
    yield 3
gen = h()
print("E", next(gen), list(gen))
print("F", sum(x for x in range(5) if x % 2))
'''
proc = subprocess.run([sys.executable, "-I", "-c", snippet], capture_output=True, text=True, timeout=30)
expected_stdout = proc.stdout
fixtures["stdout"] = {"snippet": snippet, "expected_stdout": expected_stdout}
lines = expected_stdout.strip().split("\n")
references["r_stdout"] = {"steps": [{"metric": "line_count", "value": len(lines)}, {"metric": "exit_code", "value": proc.returncode}], "answer": {"stdout": expected_stdout}}

p_a = Fraction(5, 12)
p_b_given_a = Fraction(4, 11)
p_b_given_not_a = Fraction(5, 11)
p_b = p_a * p_b_given_a + (1 - p_a) * p_b_given_not_a
p_c_given_b = Fraction(3, 10)
p_d_given_bc = Fraction(2, 9)
final = p_b * p_c_given_b * p_d_given_bc
fixtures["fraction"] = {"intermediates": {"p_a": str(p_a), "p_b_given_a": str(p_b_given_a), "p_b_given_not_a": str(p_b_given_not_a), "p_b": str(p_b), "p_c_given_b": str(p_c_given_b), "p_d_given_bc": str(p_d_given_bc)}, "final": str(final)}
references["r_fraction"] = {"steps": [{"metric": k, "value": str(v)} for k, v in fixtures["fraction"]["intermediates"].items()], "answer": {"fraction": str(final)}}

buggy = '''def search_rotated(nums, target):
    lo, hi = 0, len(nums) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        if nums[mid] == target:
            return mid
        if nums[lo] <= nums[mid]:
            if nums[lo] <= target < nums[mid]:
                hi = mid - 1
            else:
                lo = mid + 1
        else:
            if nums[mid] < target <= nums[hi]:
                lo = mid + 1
            else:
                hi = mid - 1
    return -1
'''
exec(buggy, globals())
counter = None
for n in range(8, 4, -1):
    for base in itertools.permutations(range(n), n):
        rot = list(base[n // 2:] + base[:n // 2])
        for target in range(n):
            got = search_rotated(rot, target)
            want = rot.index(target)
            if got != want:
                counter = {"nums": rot, "target": target}
                break
        if counter:
            break
    if counter:
        break
if not counter:
    raise SystemExit("no counterexample found")
actual = search_rotated(counter["nums"], counter["target"])
fixtures["counterexample"] = {"function": buggy, "domain": "nums: ANY permutation of distinct ints 0..n-1 (3<=n<=8), not necessarily a rotation of the sorted array; target: int in nums"}
references["r_counterexample"] = {"steps": [{"metric": "output_value", "value": actual}], "answer": {"counterexample": counter}}


solution9 = [
    [5, 3, 4, 6, 7, 8, 9, 1, 2],
    [6, 7, 2, 1, 9, 5, 3, 4, 8],
    [1, 9, 8, 3, 4, 2, 5, 6, 7],
    [8, 5, 9, 7, 6, 1, 4, 2, 3],
    [4, 2, 6, 8, 5, 3, 7, 9, 1],
    [7, 1, 3, 9, 2, 4, 8, 5, 6],
    [9, 6, 1, 5, 3, 7, 2, 8, 4],
    [2, 8, 7, 4, 1, 9, 6, 3, 5],
    [3, 4, 5, 2, 8, 6, 1, 7, 9],
]
cages = []
for attempt in range(500):
    random.seed(777 + attempt)
    pieces = [(0, 9, 0, 9)]
    while len(pieces) < 14:
        idx = random.randrange(len(pieces))
        r0, r1, c0, c1 = pieces[idx]
        if r1 - r0 < 2 and c1 - c0 < 2:
            continue
        if r1 - r0 >= 2 and (c1 - c0 < 2 or random.random() < 0.5):
            cut = random.randrange(r0 + 1, r1)
            pieces[idx:idx + 1] = [(r0, cut, c0, c1), (cut, r1, c0, c1)]
        else:
            cut = random.randrange(c0 + 1, c1)
            pieces[idx:idx + 1] = [(r0, r1, c0, cut), (r0, r1, cut, c1)]
    cages = []
    for r0, r1, c0, c1 in pieces:
        cells = [(r, c) for r in range(r0, r1) for c in range(c0, c1)]
        vals = [solution9[r][c] for r, c in cells]
        cages.append({"cells": cells, "sum": sum(vals)})
    if len(cages) == 14:
        break
else:
    raise SystemExit("could not build 14 cages")
givens = []
fixtures["killer"] = {"cages": cages, "givens": givens}
references["r_killer"] = {"steps": [{"metric": "rows_valid", "value": 9}, {"metric": "cols_valid", "value": 9}, {"metric": "boxes_valid", "value": 9}, {"metric": "cages_ok", "value": len(cages)}], "answer": {"grid": solution9}}

random.seed(4242)
mat = [[1 if random.random() < 0.55 else 0 for _ in range(8)] for _ in range(8)]


def permanent_prefix(m, rows):
    n = len(m[0])
    dp = [0] * (1 << n)
    dp[0] = 1
    for i in range(rows):
        ndp = [0] * (1 << n)
        for mask in range(1 << n):
            if dp[mask]:
                for j in range(n):
                    if m[i][j] and not (mask >> j) & 1:
                        ndp[mask | (1 << j)] += dp[mask]
        dp = ndp
    return sum(dp)


perm = permanent_prefix(mat, 8)
prefixes = [permanent_prefix(mat, k) for k in range(1, 9)]
sub_counts = {}
for j in (0, 3):
    if mat[0][j]:
        sub = [row[:] for row in mat]
        sub[0] = [0] * 8
        sub[0][j] = 1
        for i in range(1, 8):
            sub[i][j] = 0
        sub_counts[f"row0_col{j}"] = permanent_prefix(sub, 8)
fixtures["permanent"] = {"matrix": mat, "permanent": perm, "prefixes": prefixes, "sub_counts": sub_counts}
references["r_permanent"] = {"steps": [{"metric": f"prefix_{k}", "value": prefixes[k - 1]} for k in range(1, 9)], "answer": {"count": perm, "sub_counts": sub_counts}}

(OUT / "fixtures.json").write_text(json.dumps(fixtures, indent=1))
(OUT / "reference_answers.json").write_text(json.dumps(references, indent=1))
print("fixtures + references geschrieben")
print("knapsack optimum:", opt_val, "selection:", opt_sel)
print("counterexample:", counter, "actual:", actual)
print("stdout lines:", len(lines))
print("final fraction:", final)