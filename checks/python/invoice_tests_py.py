import sys

from candidate_loader import load_candidate


def item(name, qty, cents, cat):
    return {"name": name, "qty": qty, "unit_cents": cents, "category": cat}


def invoice_tests():
    return [
        ("regular_single", lambda: _check(lambda r: r["subtotal"] == 1000 and r["discount"] == 0 and r["tax"] == 70 and r["shipping"] == 500 and r["total"] == 1570, [item("Book", 1, 1000, "book")], "regular")),
        ("premium", lambda: _check(lambda r: r["discount"] == 50 and r["tax"] == 67 and r["total"] == 1517, [item("Book", 1, 1000, "book")], "premium")),
        ("vip_coupon_cap", lambda: _check(lambda r: r["discount"] == 150 and r["tax"] == 60 and r["total"] == 1410, [item("Book", 1, 1000, "book")], "vip", "SAVE10")),
        ("freeship_coupon", lambda: _check(lambda r: r["shipping"] == 0 and r["total"] == 1070, [item("Book", 1, 1000, "book")], "regular", "FREESHIP")),
        ("free_shipping_threshold", lambda: _check(lambda r: r["shipping"] == 0 and r["tax"] == 700 and r["total"] == 10700, [item("Book", 1, 10000, "book")], "regular")),
        ("unknown_coupon_ignored", lambda: _check(lambda r: r["discount"] == 0 and r["total"] == 1570, [item("Book", 1, 1000, "book")], "regular", "NOPE")),
        ("mixed_categories", lambda: _check(lambda r: r["tax"] == 450 and r["total"] == 3950, [item("Book", 1, 1000, "book"), item("Ring", 1, 2000, "luxury")], "regular")),
        ("proportional_remainder", lambda: _check(lambda r: r["discount"] == 150 and r["lines"][0]["discount_cents"] == 50 and r["lines"][1]["discount_cents"] == 100 and r["tax"] == 428 and r["total"] == 3778, [item("Book", 1, 1000, "book"), item("Ring", 1, 2000, "luxury")], "premium")),
        ("empty_items", lambda: _check(lambda r: r["subtotal"] == 0 and r["discount"] == 0 and r["shipping"] == 0 and r["tax"] == 0 and r["total"] == 0 and r["lines"] == [], [], "vip", "SAVE10")),
        ("quantity", lambda: _check(lambda r: r["subtotal"] == 999 and r["tax"] == 70 and r["total"] == 1569, [item("Book", 3, 333, "book")], "regular")),
        ("half_up_rounding", lambda: _check(lambda r: r["discount"] == 5 and r["tax"] == 19 and r["total"] == 619, [item("Ring", 1, 105, "luxury")], "premium")),
        ("line_structure", lambda: _check(lambda r: r["lines"][0]["name"] == "Book" and r["lines"][0]["qty"] == 2 and r["lines"][0]["line_cents"] == 1000 and r["lines"][0]["discount_cents"] == 0 and r["lines"][0]["tax_cents"] == 70, [item("Book", 2, 500, "book")], "regular")),
        ("loyalty_vip", lambda: _check(lambda r: r["discount"] == 2400 and r["tax"] == 1232 and r["shipping"] == 0 and r["total"] == 18832, [item("Book", 1, 20000, "book")], "vip")),
        ("welcome_regular", lambda: _check(lambda r: r["discount"] == 50 and r["tax"] == 67 and r["total"] == 1517, [item("Book", 1, 1000, "book")], "regular", "WELCOME5")),
        ("welcome_vip_ignored", lambda: _check(lambda r: r["discount"] == 100 and r["tax"] == 63 and r["total"] == 1463, [item("Book", 1, 1000, "book")], "vip", "WELCOME5")),
        ("weight_mid", lambda: _check(lambda r: r["shipping"] == 800 and r["total"] == 1870, [dict(item("Book", 1, 1000, "book"), weight_g=6000)], "regular")),
        ("weight_heavy", lambda: _check(lambda r: r["shipping"] == 1400 and r["total"] == 2470, [dict(item("Book", 1, 1000, "book"), weight_g=25000)], "regular")),
        ("freeship_waives_weight", lambda: _check(lambda r: r["shipping"] == 0 and r["total"] == 1070, [dict(item("Book", 1, 1000, "book"), weight_g=25000)], "regular", "FREESHIP")),
        ("threshold_keeps_weight", lambda: _check(lambda r: r["shipping"] == 300 and r["total"] == 11000, [dict(item("Book", 1, 10000, "book"), weight_g=6000)], "regular")),
        ("return_line", lambda: _check(lambda r: r["subtotal"] == 700 and r["tax"] == 49 and r["lines"][1]["tax_cents"] == -21 and r["total"] == 1249, [item("Book", 1, 1000, "book"), item("Book", -1, 300, "book")], "regular")),
        ("three_line_remainder", lambda: _check(lambda r: [l["discount_cents"] for l in r["lines"]] == [17, 17, 16] and r["tax"] == 66 and r["total"] == 1516, [item("A", 1, 333, "book"), item("B", 1, 333, "book"), item("C", 1, 334, "book")], "premium")),
        ("unknown_category_raises", lambda: _raises([item("X", 1, 100, "unknown")], "regular")),
        ("summary_format", lambda: _check(lambda r: r["summary"] == "INVOICE subtotal=1000 discount=0 shipping=500 tax=70 total=1570", [item("Book", 1, 1000, "book")], "regular")),
        ("zero_subtotal", lambda: _check(lambda r: r["subtotal"] == 0 and r["lines"] == [] and r["summary"] == "INVOICE subtotal=0 discount=0 shipping=0 tax=0 total=0", [item("Book", 0, 500, "book")], "vip")),
    ]


def _raises(items, customer_type, coupon=None):
    try:
        load_candidate(sys.argv[1]).calculate_invoice(items, customer_type, coupon)
    except ValueError:
        return
    raise AssertionError("expected ValueError for unknown category")


def _check(pred, items, customer_type, coupon=None):
    result = load_candidate(sys.argv[1]).calculate_invoice(items, customer_type, coupon)
    assert pred(result), f"unexpected result: {result}"