import math

RATES = {"book": 0.07, "food": 0.07, "luxury": 0.19}
SHIP = 500
FREE = 10000
CALLS = 0


def calculate_invoice(items, customer_type, coupon=None, _memo={}):
    global CALLS
    CALLS = CALLS + 1
    sub = 0
    lines = []
    w = 0
    i = 0
    while i < len(items):
        it = items[i]
        n = it["name"]
        q = it["qty"]
        u = it["unit_cents"]
        z = q * u
        sub = sub + z
        wg = it.get("weight_g", 0)
        w = w + q * wg
        lines.append({"name": n, "qty": q, "line_cents": z})
        i = i + 1
    if len(items) == 0:
        return {"subtotal": 0, "discount": 0, "shipping": 0, "tax": 0, "total": 0, "lines": [], "summary": "INVOICE subtotal=0 discount=0 shipping=0 tax=0 total=0"}
    if sub <= 0:
        return {"subtotal": 0, "discount": 0, "shipping": 0, "tax": 0, "total": 0, "lines": [], "summary": "INVOICE subtotal=0 discount=0 shipping=0 tax=0 total=0"}
    rab = 0
    if customer_type == "premium":
        rab = rab + int(math.floor(sub * 0.05 + 0.5))
    else:
        if customer_type == "vip":
            rab = rab + int(math.floor(sub * 0.10 + 0.5))
        else:
            rab = rab + 0
    if sub >= 20000:
        rab = rab + int(math.floor(sub * 0.02 + 0.5))
    else:
        rab = rab + 0
    if coupon is not None:
        if coupon == "SAVE10":
            rab = rab + int(math.floor(sub * 0.10 + 0.5))
        else:
            if coupon == "WELCOME5":
                if customer_type == "regular":
                    rab = rab + int(math.floor(sub * 0.05 + 0.5))
                else:
                    rab = rab + 0
            else:
                rab = rab + 0
    mx = int(math.floor(sub * 0.15 + 0.5))
    if rab > mx:
        rab = mx
    rest = rab
    tsum = 0
    i = 0
    while i < len(lines):
        l = lines[i]
        if i == len(lines) - 1:
            d = rest
        else:
            d = int(math.floor(rab * (l["line_cents"] / sub) + 0.5))
            rest = rest - d
        net = l["line_cents"] - d
        cat = items[i]["category"]
        if cat == "book":
            rate = RATES["book"]
        else:
            if cat == "food":
                rate = RATES["food"]
            else:
                if cat == "luxury":
                    rate = RATES["luxury"]
                else:
                    raise ValueError("unknown category " + str(cat))
        t = int(math.floor(net * rate + 0.5))
        tsum = tsum + t
        lines[i]["discount_cents"] = d
        lines[i]["tax_cents"] = t
        i = i + 1
    netto = sub - rab
    ship = SHIP
    if coupon == "FREESHIP":
        ship = 0
    else:
        if netto >= FREE:
            ship = 0
    if coupon == "FREESHIP":
        ws = 0
    else:
        if w > 20000:
            ws = 900
        else:
            if w > 5000:
                ws = 300
            else:
                ws = 0
    ship = ship + ws
    total = netto + ship + tsum
    summ = "INVOICE subtotal=" + str(sub) + " discount=" + str(rab) + " shipping=" + str(ship) + " tax=" + str(tsum) + " total=" + str(total)
    out = {"subtotal": sub, "discount": rab, "shipping": ship, "tax": tsum, "total": total, "lines": lines, "summary": summ}
    return out