import sys
from pathlib import Path

import solvers

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent))
from verify_common import write_fixture_files

STATEMENTS = {
    "m_modular": "Let N = 3^2026. Compute N mod 1000, N mod 8 and N mod 125 exactly.",
    "m_lcm": "Count ordered pairs (x, y) of positive integers with lcm(x, y) = 720. Report the ordered count, the count with x <= y, and the count with x = y.",
    "m_inclusion": "Among the integers 1 to 10000, count how many are divisible by none of 2, 3, 5, 7; how many by exactly one of them; and how many by all four.",
    "m_geometry": "A right triangle has legs 9 and 12. A square is inscribed so that one side lies on the hypotenuse and the two opposite vertices lie on the legs. Give the square's side as a reduced fraction (numerator and denominator), the hypotenuse length, and the altitude to the hypotenuse as a reduced fraction (numerator and denominator).",
    "m_recurrence": "The sequence satisfies a_1 = 1, a_2 = 1 and a_n = a_{n-1} + 2*a_{n-2} for n >= 3. Compute a_20 mod 1000, a_10 mod 1000 and a_20 mod 7.",
    "m_legendre": "Find the smallest positive integer n such that n! is divisible by 2^20 * 3^10 * 5^5. Report n, the exponent of 2 in n!, and the exponent of 5 in n!.",
}

fixtures = {}
references = {}
for name, fn in solvers.TRUTH.items():
    truth = fn()
    fixtures[name] = {"statement": STATEMENTS[name], "answer_keys": list(truth)}
    references[name] = {
        "steps": [{"metric": key, "value": value} for key, value in truth.items()],
        "answer": dict(truth),
    }

if __name__ == "__main__":
    write_fixture_files(OUT, fixtures, references)
    print("math fixtures + references geschrieben")
    for name, ref in references.items():
        print(name, ref["answer"])
