import math
from fractions import Fraction


def modular():
    return {"mod1000": pow(3, 2026, 1000), "mod8": pow(3, 2026, 8), "mod125": pow(3, 2026, 125)}


def lcm_counts():
    ordered = unordered = equal = 0
    for x in range(1, 721):
        for y in range(1, 721):
            if math.lcm(x, y) == 720:
                ordered += 1
                if x <= y:
                    unordered += 1
                if x == y:
                    equal += 1
    return {"ordered": ordered, "unordered": unordered, "equal": equal}


def inclusion():
    primes = [2, 3, 5, 7]
    none = exactly_one = all_four = 0
    for n in range(1, 10001):
        count = sum(1 for p in primes if n % p == 0)
        if count == 0:
            none += 1
        if count == 1:
            exactly_one += 1
        if count == 4:
            all_four += 1
    return {"none": none, "exactly_one": exactly_one, "all_four": all_four}


def geometry():
    leg_a, leg_b = 9, 12
    hyp = math.isqrt(leg_a * leg_a + leg_b * leg_b)
    altitude = Fraction(leg_a * leg_b, hyp)
    side = Fraction(hyp) * altitude / (Fraction(hyp) + altitude)
    return {
        "side_num": side.numerator,
        "side_den": side.denominator,
        "hypotenuse": hyp,
        "alt_num": altitude.numerator,
        "alt_den": altitude.denominator,
    }


def recurrence():
    a = [0, 1, 1]
    for n in range(3, 21):
        a.append(a[n - 1] + 2 * a[n - 2])
    return {"a20_mod1000": a[20] % 1000, "a10_mod1000": a[10] % 1000, "a20_mod7": a[20] % 7}


def legendre():
    def vp(n, p):
        total = 0
        pk = p
        while pk <= n:
            total += n // pk
            pk *= p
        return total

    need = {2: 20, 3: 10, 5: 5}
    n = 1
    while not all(vp(n, p) >= e for p, e in need.items()):
        n += 1
    return {"n": n, "v2": vp(n, 2), "v5": vp(n, 5)}


TRUTH = {
    "m_modular": modular,
    "m_lcm": lcm_counts,
    "m_inclusion": inclusion,
    "m_geometry": geometry,
    "m_recurrence": recurrence,
    "m_legendre": legendre,
}

if __name__ == "__main__":
    for name, fn in TRUTH.items():
        print(name, fn())
