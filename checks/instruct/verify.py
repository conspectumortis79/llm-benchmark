import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from textutil import acrostic, banned_checks, count_word, letter_checks, paragraphs, required_checks, sentence_constraint_checks, sentences, words
from verify_common import load_fixtures, metric_equals, run_fixture_verifiers

FIXTURES = load_fixtures(__file__)


def verify_stack(f, cand):
    text = cand.get("text", "")
    checks = sentence_constraint_checks(f, text, "number")
    checks += required_checks("required", f["required"], text)
    checks += banned_checks("banned", f["banned"], text)
    return checks, [("word_count", len(words(text))), ("sentence_count", len(sentences(text)))]


def verify_conditional(f, cand):
    text = cand.get("text", "")
    sents = sentences(text)
    wc, sc = len(words(text)), len(sents)
    first = sents[0].split()[0].lower() if sents and sents[0].split() else ""
    last = sents[-1].split()[-1].lower().rstrip(".,!?") if sents and sents[-1].split() else ""
    checks = [
        ("exact_sentence_count", sc == f["exact_sentences"]),
        ("first_word", first == f["first_word"].lower()),
        ("last_word", last == f["last_word"].lower()),
        ("word_range", f["word_min"] <= wc <= f["word_max"]),
        ("cond_budget_digit", all(re.search(r"\d", s) for s in sents if "budget" in s.lower())),
        ("cond_venue_place", all("dock" in s.lower() for s in sents if "venue" in s.lower())),
    ]
    checks += required_checks("required", f["required"], text)
    checks += banned_checks("banned", f["banned"], text)
    return checks, [("word_count", wc), ("sentence_count", sc)]


def is_count(value):
    return isinstance(value, int) and not isinstance(value, bool)


def is_amount(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def item_valid(item):
    return (
        isinstance(item, dict)
        and "name" in item
        and is_count(item.get("qty")) and item["qty"] >= 1
        and is_amount(item.get("price")) and item["price"] > 0
    )


def line_amount(item):
    qty, price = item.get("qty", 0), item.get("price", 0)
    return qty * price if is_amount(qty) and is_amount(price) else None


def verify_json(f, cand):
    title = cand.get("title")
    title = title if isinstance(title, str) else ""
    items = cand.get("items")
    items = items if isinstance(items, list) else []
    amounts = [line_amount(item) for item in items if isinstance(item, dict)]
    checks = [
        ("title_words", len(words(title)) == f["title_words"]),
        ("items_count", len(items) == f["items_count"]),
    ]
    checks += [(f"item_schema_{i}", i < len(items) and item_valid(items[i])) for i in range(f["items_count"])]
    names = [item.get("name") for item in items if isinstance(item, dict)]
    checks.append(("names_exact", all(isinstance(n, str) for n in names) and sorted(names) == sorted(f["names"])))
    computed = round(sum(amount for amount in amounts if amount is not None), 2)
    checks.append(("total_correct", None not in amounts and metric_equals(cand.get("total"), computed)))
    checks += banned_checks("banned_title", f["banned_title"], title)
    return checks, [("item_count", len(items)), ("total", computed)]


def verify_positional(f, cand):
    text = cand.get("text", "")
    paras = paragraphs(text)
    checks = [("paragraph_count", len(paras) == f["paragraph_count"])]
    for i, want in enumerate(f["paragraph_words"]):
        got = len(words(paras[i])) if i < len(paras) else -1
        checks.append((f"paragraph_{i}_words", got == want))
    for i, start in enumerate(f["paragraph_starts"]):
        first = paras[i].split()[0].lower() if i < len(paras) and paras[i].split() else ""
        checks.append((f"paragraph_{i}_start", first == start.lower()))
    the_count = sum(count_word(p, "the") for p in paras)
    checks.append(("the_count", the_count == f["the_count"]))
    checks += banned_checks("banned", f["banned"], text)
    return checks, [("paragraph_count", len(paras)), ("word_count", len(words(text)))]


def verify_lipogram(f, cand):
    text = cand.get("text", "")
    sents = sentences(text)
    wc, sc = len(words(text)), len(sents)
    checks = letter_checks("no_letter", f["forbidden_letters"], text)
    checks += [
        ("acrostic", acrostic(text) == f["acrostic"]),
        ("exact_sentence_count", sc == f["exact_sentences"]),
        ("word_range", f["word_min"] <= wc <= f["word_max"]),
    ]
    checks += required_checks("required", f["required"], text)
    checks += banned_checks("banned", f["banned"], text)
    return checks, [("word_count", wc), ("sentence_count", sc)]


VERIFIERS = {
    "if_stack": verify_stack,
    "if_conditional": verify_conditional,
    "if_json": verify_json,
    "if_positional": verify_positional,
    "if_lipogram": verify_lipogram,
}


if __name__ == "__main__":
    run_fixture_verifiers(VERIFIERS, FIXTURES)
