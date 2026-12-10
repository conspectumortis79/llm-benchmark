import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent
random.seed(20261210)

TARGET_CHARS = 250000

fixtures = {}
references = {}

WORDS = (
    "system service module cluster node registry pipeline gateway broker adapter controller "
    "scheduler monitor probe agent daemon worker queue buffer cache shard replica tenant "
    "policy quota budget ledger invoice contract vendor shipment pallet crate depot hangar "
    "turbine generator compressor valve gasket bearing rotor stator coil sensor actuator "
    "report digest summary bulletin memo annex appendix schedule roster manifest inventory"
).split()

VERBS = (
    "requires supports tracks validates rejects forwards batches retries escalates archives "
    "restores migrates synchronizes throttles aggregates reconciles audits benchmarks"
).split()


def sentence(min_words=8, max_words=16):
    n = random.randint(min_words, max_words)
    words = [random.choice(WORDS) for _ in range(n)]
    words[0] = words[0].capitalize()
    verb = random.choice(VERBS)
    return " ".join(words[:3]) + " " + verb + " " + " ".join(words[3:]) + "."


def paragraph(sentences=3):
    return " ".join(sentence() for _ in range(sentences))


def code(prefix, digits=6):
    return prefix + "-" + "".join(str(random.randint(0, 9)) for _ in range(digits))


NEEDLE_SPECS = [
    ("generator_unit_7", "Generator Unit 7", "calibration_code", "CAL"),
    ("vault_north", "Vault North", "vault_code", "VLT"),
    ("pipeline_orion", "Pipeline Orion", "license_key", "LIC"),
    ("contract_helios", "Contract Helios", "contract_id", "CTR"),
    ("compressor_b12", "Compressor B12", "serial_number", "SER"),
    ("batch_kilo", "Batch Kilo", "batch_reference", "BTH"),
    ("sensor_array_9", "Sensor Array 9", "checksum", "CHK"),
    ("depot_south", "Depot South", "access_pin", "PIN"),
    ("turbine_west", "Turbine West", "firmware_tag", "FRM"),
    ("ledger_2024", "Ledger 2024", "warranty_code", "WRN"),
    ("shipment_atlas", "Shipment Atlas", "audit_ref", "AUD"),
    ("gateway_delta", "Gateway Delta", "routing_key", "RTK"),
]

NEAR_MISS = {
    "Generator Unit 7": "Generator Unit 70",
    "Vault North": "Vault North Annex",
    "Pipeline Orion": "Pipeline Orion II",
    "Contract Helios": "Contract Helios Renewal",
    "Compressor B12": "Compressor B120",
    "Batch Kilo": "Batch Kilo Reserve",
    "Sensor Array 9": "Sensor Array 90",
    "Depot South": "Depot South Yard",
    "Turbine West": "Turbine West Backup",
    "Ledger 2024": "Ledger 2024 Draft",
    "Shipment Atlas": "Shipment Atlas II",
    "Gateway Delta": "Gateway Delta Legacy",
}


def build_needle():
    total_entries = 720
    needle_positions = sorted(random.sample(range(60, total_entries - 20), len(NEEDLE_SPECS)))
    needles = {}
    for (key, entity, attr, prefix), pos in zip(NEEDLE_SPECS, needle_positions):
        needles[pos] = {"key": key, "entity": entity, "attr": attr, "prefix": prefix, "value": code(prefix), "id": f"KB-{pos + 1:04d}"}
    lines = ["KNOWLEDGE BASE EXPORT - ACME INDUSTRIAL", "Export date: 2026-12-01", ""]
    near_miss_slots = set()
    for pos in needles:
        near_miss_slots.add(pos + 1)
    for i in range(total_entries):
        entry_id = f"KB-{i + 1:04d}"
        if i in needles:
            n = needles[i]
            title = f"Maintenance record for {n['entity']}"
            body = paragraph(2)
            lines.append(f"[{entry_id}] {title}")
            lines.append(body)
            lines.append(f"Fields: owner=team-{random.randint(1, 40)}, status=active, {n['attr']}={n['value']}")
            lines.append("")
        elif i in near_miss_slots:
            parent = needles[i - 1]
            entity = NEAR_MISS[parent["entity"]]
            lines.append(f"[{entry_id}] Maintenance record for {entity}")
            lines.append(paragraph(2))
            lines.append(f"Fields: owner=team-{random.randint(1, 40)}, status=active, {parent['attr']}={code(parent['prefix'])}")
            lines.append("")
        else:
            entity = f"{random.choice(WORDS).capitalize()} {random.choice(WORDS).capitalize()} {random.randint(1, 999)}"
            lines.append(f"[{entry_id}] Operational note for {entity}")
            lines.append(paragraph(random.randint(2, 3)))
            lines.append(f"Fields: owner=team-{random.randint(1, 40)}, status={random.choice(['active', 'review', 'archived'])}, ref={code('REF', 4)}")
            lines.append("")
    document = "\n".join(lines)
    questions = [{"key": key, "question": f"What is the exact {attr} documented for {entity}?"} for key, entity, attr, _ in NEEDLE_SPECS]
    expected_values = {n["key"]: n["value"] for n in needles.values()}
    expected_sources = {n["key"]: n["id"] for n in needles.values()}
    fixtures["needle"] = {
        "document": document,
        "questions": questions,
        "expected_values": expected_values,
        "expected_sources": expected_sources,
        "entry_count": total_entries,
    }
    references["c_needle"] = {
        "steps": [
            {"metric": "entry_count", "value": total_entries},
            {"metric": "values_found", "value": len(NEEDLE_SPECS)},
            {"metric": "sources_found", "value": len(NEEDLE_SPECS)},
        ],
        "answer": {"values": expected_values, "sources": expected_sources},
    }
    return document


REGIONS = ["EMEA", "APAC", "AMER"]


def build_crossref():
    customers = []
    for i in range(280):
        customers.append({
            "id": f"C-{i + 1:04d}",
            "name": f"{random.choice(WORDS).capitalize()} {random.choice(WORDS).capitalize()} {random.choice(['GmbH', 'Ltd', 'SA', 'BV', 'KK'])}",
            "region": random.choice(REGIONS),
            "tier": random.choice(["gold", "silver", "bronze"]),
        })
    projects = []
    for i in range(380):
        projects.append({
            "id": f"P-{i + 1:04d}",
            "customer": random.choice(customers)["id"],
            "name": f"{random.choice(WORDS).capitalize()} {random.choice(WORDS).capitalize()}",
            "status": random.choice(["active", "closed", "paused"]),
        })
    invoices = []
    for i in range(520):
        invoices.append({
            "id": f"INV-{i + 1:05d}",
            "project": random.choice(projects)["id"],
            "amount": round(random.uniform(300, 9000), 2),
            "due": f"2026-{random.randint(6, 12):02d}-{random.randint(1, 28):02d}",
        })
    payments = []
    paid_ids = random.sample([inv["id"] for inv in invoices], 330)
    inv_by_id = {inv["id"]: inv for inv in invoices}
    for i, inv_id in enumerate(paid_ids):
        payments.append({
            "id": f"PAY-{i + 1:05d}",
            "invoice": inv_id,
            "amount": inv_by_id[inv_id]["amount"],
            "date": f"2026-{random.randint(7, 12):02d}-{random.randint(1, 28):02d}",
        })
    cust_by_id = {c["id"]: c for c in customers}
    proj_by_id = {p["id"]: p for p in projects}
    paid_set = {p["invoice"] for p in payments}

    def inv_region(inv):
        return cust_by_id[proj_by_id[inv["project"]]["customer"]]["region"]

    unpaid_emea = sorted(inv["id"] for inv in invoices if inv["id"] not in paid_set and inv_region(inv) == "EMEA")
    unpaid_emea_total = round(sum(inv_by_id[i]["amount"] for i in unpaid_emea), 2)
    paid_by_customer = {}
    for pay in payments:
        inv = inv_by_id[pay["invoice"]]
        cust = proj_by_id[inv["project"]]["customer"]
        paid_by_customer[cust] = round(paid_by_customer.get(cust, 0) + pay["amount"], 2)
    top_payer_id = max(paid_by_customer, key=lambda c: paid_by_customer[c])
    top_payer = cust_by_id[top_payer_id]["name"]
    apac_overdue = set()
    for inv in invoices:
        if inv["id"] in paid_set or inv["due"] >= "2026-11-01":
            continue
        if inv_region(inv) == "APAC":
            apac_overdue.add(inv["project"])
    target_project = None
    paid_per_project = {}
    for p in payments:
        proj = inv_by_id[p["invoice"]]["project"]
        paid_per_project[proj] = paid_per_project.get(proj, 0) + 1
    for proj in sorted(paid_per_project):
        if paid_per_project[proj] >= 3:
            target_project = proj
            break
    target_paid = round(sum(p["amount"] for p in payments if inv_by_id[p["invoice"]]["project"] == target_project), 2)
    top_values = sorted(paid_by_customer.values(), reverse=True)
    assert top_values[0] > top_values[1]
    used_customers = {p["customer"] for p in projects}
    without_projects = sum(1 for c in customers if c["id"] not in used_customers)

    lines = ["FINANCIAL DATA EXPORT - FISCAL YEAR 2026", ""]
    lines.append("=== SECTION: CUSTOMERS ===")
    for c in customers:
        lines.append(f"{c['id']} | name={c['name']} | region={c['region']} | tier={c['tier']}")
    lines.append("")
    lines.append(paragraph(4))
    lines.append("")
    lines.append("=== SECTION: PROJECTS ===")
    for p in projects:
        lines.append(f"{p['id']} | customer={p['customer']} | name={p['name']} | status={p['status']}")
    lines.append("")
    lines.append(paragraph(4))
    lines.append("")
    lines.append("=== SECTION: INVOICES ===")
    for inv in invoices:
        lines.append(f"{inv['id']} | project={inv['project']} | amount={inv['amount']:.2f} | due={inv['due']}")
    lines.append("")
    lines.append(paragraph(4))
    lines.append("")
    lines.append("=== SECTION: PAYMENTS ===")
    for pay in payments:
        lines.append(f"{pay['id']} | invoice={pay['invoice']} | amount={pay['amount']:.2f} | date={pay['date']}")
    lines.append("")
    document = "\n".join(lines)
    while len(document) < TARGET_CHARS:
        document += "\n" + paragraph(4) + "\n"
    fixtures["crossref"] = {
        "document": document,
        "target_project": target_project,
        "invoice_amounts": {inv["id"]: inv["amount"] for inv in invoices},
        "expected": {
            "unpaid_emea_total": unpaid_emea_total,
            "unpaid_emea_invoices": unpaid_emea,
            "top_payer": top_payer,
            "apac_overdue_projects": len(apac_overdue),
            "project_paid_total": target_paid,
            "customers_without_projects": without_projects,
        },
        "counts": {"customers": len(customers), "projects": len(projects), "invoices": len(invoices), "payments": len(payments)},
    }
    references["c_crossref"] = {
        "steps": [
            {"metric": "customer_count", "value": len(customers)},
            {"metric": "invoice_count", "value": len(invoices)},
            {"metric": "unpaid_emea_count", "value": len(unpaid_emea)},
            {"metric": "unpaid_emea_sum", "value": unpaid_emea_total},
        ],
        "answer": {
            "unpaid_emea_total": unpaid_emea_total,
            "unpaid_emea_invoices": unpaid_emea,
            "top_payer": top_payer,
            "apac_overdue_projects": len(apac_overdue),
            "project_paid_total": target_paid,
            "customers_without_projects": without_projects,
        },
    }
    return document


def build_statetrack():
    keys = [f"reg_{i:02d}" for i in range(1, 41)]
    state = {}
    for i, k in enumerate(keys):
        state[k] = random.randint(0, 200) if i % 2 == 0 else random.choice(WORDS) + "-" + str(random.randint(10, 99))
    initial = dict(state)
    ops = []
    checkpoints = {}
    num_ops = 700

    def numeric_keys():
        return [k for k, v in state.items() if isinstance(v, int)]

    def string_keys():
        return [k for k, v in state.items() if isinstance(v, str)]

    for idx in range(1, num_ops + 1):
        kind = random.choice(["SET", "SET", "ADD", "APPEND", "SWAP", "COPY", "DEL", "IFGT"])
        if kind == "SET":
            k = random.choice(keys)
            v = random.randint(0, 500) if random.random() < 0.6 else random.choice(WORDS) + "-" + str(random.randint(10, 99))
            ops.append(f"OP {idx:04d}: SET {k} {v}")
            state[k] = v
        elif kind == "ADD":
            pool = numeric_keys()
            k = random.choice(pool) if pool else random.choice(keys)
            n = random.randint(-50, 80)
            ops.append(f"OP {idx:04d}: ADD {k} {n}")
            state[k] = (state[k] if isinstance(state.get(k), int) else 0) + n
        elif kind == "APPEND":
            pool = string_keys()
            k = random.choice(pool) if pool else random.choice(keys)
            suffix = random.choice(WORDS)
            ops.append(f'OP {idx:04d}: APPEND {k} "{suffix}"')
            state[k] = (state[k] if isinstance(state.get(k), str) else "") + suffix
        elif kind == "SWAP":
            k1, k2 = random.sample(keys, 2)
            ops.append(f"OP {idx:04d}: SWAP {k1} {k2}")
            state[k1], state[k2] = state.get(k2), state.get(k1)
            state = {k: v for k, v in state.items() if v is not None}
        elif kind == "COPY":
            k1, k2 = random.sample(keys, 2)
            ops.append(f"OP {idx:04d}: COPY {k1} {k2}")
            if k1 in state:
                state[k2] = state[k1]
            else:
                state.pop(k2, None)
        elif kind == "DEL":
            k = random.choice(keys)
            ops.append(f"OP {idx:04d}: DEL {k}")
            state.pop(k, None)
        else:
            pool = numeric_keys()
            k = random.choice(pool) if pool else random.choice(keys)
            threshold = random.randint(0, 300)
            newval = random.randint(0, 100)
            ops.append(f"OP {idx:04d}: IFGT {k} {threshold} THEN SET {k} {newval}")
            if isinstance(state.get(k), int) and state[k] > threshold:
                state[k] = newval
        if idx in (250, 500):
            checkpoints[idx] = {k: state.get(k) for k in keys[:5]}

    lines = ["STATE CHANGELOG - SERVICE REGISTRY", "Initial state:"]
    for k in keys:
        v = initial[k]
        lines.append(f"  {k} = {json.dumps(v)}")
    lines.append("")
    lines.append("Operation semantics: SET assigns an int or string. ADD adds an int to the current int value (missing or non-int counts as 0). APPEND concatenates to the current string value (missing or non-string counts as empty). SWAP exchanges two keys (missing keys are removed from the pair). COPY overwrites the second key with the first (a missing source removes the target). DEL removes a key. IFGT k n THEN SET k m assigns m only if k holds an int greater than n. Operations apply strictly in order.")
    lines.append("")
    op_index = 0
    for block_start in range(0, num_ops, 25):
        for op in ops[block_start:block_start + 25]:
            lines.append(op)
            op_index += 1
            if op_index in checkpoints:
                lines.append(f"CHECKPOINT AFTER OP {op_index:04d}")
        lines.append("")
        lines.append("Operator note: " + paragraph(3))
        lines.append("")
    document = "\n".join(lines)
    while len(document) < TARGET_CHARS:
        document += "\nOperator note: " + paragraph(4) + "\n"
    final_keys = [k for k in keys if k in state][:12]
    expected_final = {k: state[k] for k in final_keys}
    expected_checkpoints = {str(cp): vals for cp, vals in checkpoints.items()}
    fixtures["statetrack"] = {
        "document": document,
        "final_keys": final_keys,
        "checkpoint_keys": keys[:5],
        "expected_final": expected_final,
        "expected_checkpoints": expected_checkpoints,
        "op_count": num_ops,
    }
    numeric_sum = sum(v for v in expected_final.values() if isinstance(v, int))
    checkpoint_sum = sum(v for vals in expected_checkpoints.values() for v in vals.values() if isinstance(v, int))
    references["c_statetrack"] = {
        "steps": [
            {"metric": "ops_total", "value": num_ops},
            {"metric": "final_numeric_sum", "value": numeric_sum},
            {"metric": "checkpoint_numeric_sum", "value": checkpoint_sum},
        ],
        "answer": {"final": expected_final, "checkpoints": expected_checkpoints},
    }
    return document


docs = {"needle": build_needle(), "crossref": build_crossref(), "statetrack": build_statetrack()}
(OUT / "fixtures.json").write_text(json.dumps(fixtures, indent=1, ensure_ascii=False), encoding="utf-8")
(OUT / "reference_answers.json").write_text(json.dumps(references, indent=1, ensure_ascii=False), encoding="utf-8")
for name, doc in docs.items():
    print(f"{name}: {len(doc)} chars (~{len(doc) // 4} tokens)")
print("fixtures + references geschrieben")
