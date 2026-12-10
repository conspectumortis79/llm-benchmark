import json
import re
import sys
from pathlib import Path

from text_metrics import sentences, word_edit_ops, words

HERE = Path(__file__).resolve().parent


def load_candidate(path):
    raw = Path(path).read_text(encoding="utf-8").strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", raw, re.S)
    if fence:
        raw = fence.group(1).strip()
    try:
        return json.loads(raw)
    except Exception:
        pass
    cleaned = re.sub(r"//[^\n]*", "", raw)
    cleaned = re.sub(r"/\*.*?\*/", "", cleaned, flags=re.S)
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    try:
        return json.loads(cleaned)
    except Exception:
        return None


def norm(text):
    return re.sub(r"\s+", " ", text).strip()


def verify_rewrite(f, cand):
    text = cand.get("text", "")
    low = text.lower()
    sents = sentences(text)
    wc, sc = len(words(text)), len(sents)
    checks = [
        ("exact_word_count", wc == f["exact_words"]),
        ("exact_sentence_count", sc == f["exact_sentences"]),
    ]
    checks += [(f"sentence_{i}_words", len(words(s)) == f["words_per_sentence"]) for i, s in enumerate(sents[:f["exact_sentences"]])]
    acrostic = "".join(s.strip()[0].upper() for s in sents if s.strip())
    checks.append(("acrostic", acrostic == f["acrostic"]))
    checks += [(f"sentence_{i}_one_number", len(re.findall(r"\d", s)) > 0 and len(re.findall(r"\d+[\d:.\-]*", s)) == f["numbers_per_sentence"]) for i, s in enumerate(sents[:f["exact_sentences"]])]
    checks += [(f"required_{w}", w.lower() in low) for w in f["required"]]
    checks += [(f"banned_{w}", w.lower() not in low) for w in f["banned"]]
    checks += [(f"number_{n}", n in text) for n in f["numbers"]]
    checks += [(f"entity_{e}", e in text) for e in f["entities"]]
    process = [("word_count", wc), ("sentence_count", sc)]
    return checks, process


def verify_extract(f, cand):
    fields = cand.get("fields", {})
    checks = []
    for key, want in f["truth"].items():
        got = fields.get(key)
        if isinstance(want, str):
            ok = isinstance(got, str) and norm(got).lower() == norm(want).lower()
        else:
            ok = got == want
        checks.append((f"field_{key}", ok))
    process = [("field_count", len(fields))]
    return checks, process


def verify_summary(f, cand):
    text = cand.get("text", "")
    low = text.lower()
    sents = sentences(text)
    wc, sc = len(words(text)), len(sents)
    checks = [
        ("exact_sentence_count", sc == f["exact_sentences"]),
        ("max_words", wc <= f["max_words"]),
    ]
    checks += [(f"sentence_{i}_max_words", len(words(s)) <= f["max_words_per_sentence"]) for i, s in enumerate(sents[:f["exact_sentences"]])]
    checks += [(f"fact_{w}", w.lower() in low) for w in f["required"]]
    checks += [(f"no_obsolete_{w}", w.lower() not in low) for w in f["banned"]]
    checks += [(f"sentence_{i}_keyword", i < len(sents) and f["sentence_keywords"][i].lower() in sents[i].lower()) for i in range(f["exact_sentences"])]
    process = [("word_count", wc), ("sentence_count", sc)]
    return checks, process


def verify_lipogram(f, cand):
    text = cand.get("text", "")
    low = text.lower()
    wc = len(words(text))
    checks = [(f"lipogram_no_{letter}", letter.lower() not in low) for letter in f["forbidden_letters"]]
    checks.append(("word_count_range", f["word_min"] <= wc <= f["word_max"]))
    checks += [(f"required_{w}", w.lower() in low) for w in f["required"]]
    checks += [(f"banned_{w}", w.lower() not in low) for w in f["banned"]]
    checks += [(f"number_{n}", n in text) for n in f["numbers"]]
    process = [("word_count", wc)]
    return checks, process


def verify_reply(f, cand):
    text = cand.get("text", "")
    low = text.lower()
    wc = len(words(text))
    checks = [("word_count_range", f["word_min"] <= wc <= f["word_max"])]
    checks += [(f"answer_{w}", w.lower() in low) for w in f["required"]]
    checks += [(f"banned_{w}", w.lower() not in low) for w in f["banned"]]
    checks += [(f"commit_{w}", w.lower() in low) for w in f["commit"]]
    answered = sum(1 for w in f["required"] if w.lower() in low)
    checks.append(("all_questions_answered", answered == f["questions"]))
    process = [("word_count", wc), ("questions_answered", answered)]
    return checks, process


def verify_edit(f, cand):
    text = cand.get("text", "")
    ops = word_edit_ops(f["source"], text)
    checks = [
        ("matches_expected", norm(text) == norm(f["expected"])),
        ("minimal_edit", ops <= f["max_edits"]),
    ]
    checks += [(f"protected_{p}", p in text) for p in f["protected"]]
    process = [("edits_made", ops), ("word_count", len(words(text)))]
    return checks, process


VERIFIERS = {
    "t_rewrite": verify_rewrite,
    "t_extract": verify_extract,
    "t_summary": verify_summary,
    "t_lipogram": verify_lipogram,
    "t_reply": verify_reply,
    "t_edit": verify_edit,
}


def main():
    task_id, path = sys.argv[1], sys.argv[2]
    fixtures = json.loads((HERE / "fixtures.json").read_text(encoding="utf-8"))
    cand = load_candidate(path)
    if not isinstance(cand, dict) or "answer" not in cand:
        print(json.dumps({"passed": 0, "total": 1, "checks": [{"name": "json_answer", "ok": False}], "process_passed": 0, "process_total": 0, "process_checks": []}))
        return
    checks, process = VERIFIERS[task_id](fixtures[task_id], cand["answer"])
    steps = {s.get("metric"): s.get("value") for s in cand.get("steps", []) if isinstance(s, dict)}
    process_checks = []
    for name, actual in process:
        process_checks.append({"name": name, "ok": steps.get(name) == actual, "reported": steps.get(name), "actual": actual})
    print(json.dumps({
        "passed": sum(1 for _, ok in checks if ok),
        "total": len(checks),
        "checks": [{"name": n, "ok": bool(ok)} for n, ok in checks],
        "process_passed": sum(1 for c in process_checks if c["ok"]),
        "process_total": len(process_checks),
        "process_checks": process_checks,
    }))


if __name__ == "__main__":
    main()
