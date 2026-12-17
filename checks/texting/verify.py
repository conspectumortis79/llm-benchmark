import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from textutil import banned_checks, contains_term, letter_checks, required_checks, sentence_constraint_checks, sentences, word_edit_ops, words
from verify_common import load_fixtures, run_fixture_verifiers, squash

FIXTURES = load_fixtures(__file__)


def verify_rewrite(f, cand):
    text = cand.get("text", "")
    checks = sentence_constraint_checks(f, text, "one_number")
    checks += required_checks("required", f["required"], text)
    checks += banned_checks("banned", f["banned"], text)
    checks += [(f"number_{n}", contains_term(text, n)) for n in f["numbers"]]
    checks += [(f"entity_{e}", contains_term(text, e)) for e in f["entities"]]
    return checks, [("word_count", len(words(text))), ("sentence_count", len(sentences(text)))]


def field_matches(got, want):
    if isinstance(want, str):
        return isinstance(got, str) and squash(got).lower() == squash(want).lower()
    if isinstance(want, bool):
        return isinstance(got, bool) and got is want
    if isinstance(want, int):
        return isinstance(got, int) and not isinstance(got, bool) and got == want
    return type(got) is type(want) and got == want


def verify_extract(f, cand):
    fields = cand.get("fields", {})
    checks = []
    for key, want in f["truth"].items():
        checks.append((f"field_{key}", field_matches(fields.get(key), want)))
    return checks, [("field_count", len(fields))]


def verify_summary(f, cand):
    text = cand.get("text", "")
    sents = sentences(text)
    wc, sc = len(words(text)), len(sents)
    checks = [
        ("exact_sentence_count", sc == f["exact_sentences"]),
        ("max_words", wc <= f["max_words"]),
    ]
    checks += [(f"sentence_{i}_max_words", i < len(sents) and len(words(sents[i])) <= f["max_words_per_sentence"]) for i in range(f["exact_sentences"])]
    checks += required_checks("fact", f["required"], text)
    checks += banned_checks("no_obsolete", f["banned"], text)
    checks += [(f"sentence_{i}_keyword", i < len(sents) and f["sentence_keywords"][i].lower() in sents[i].lower()) for i in range(f["exact_sentences"])]
    return checks, [("word_count", wc), ("sentence_count", sc)]


def verify_lipogram(f, cand):
    text = cand.get("text", "")
    wc = len(words(text))
    checks = letter_checks("lipogram_no", f["forbidden_letters"], text)
    checks.append(("word_count_range", f["word_min"] <= wc <= f["word_max"]))
    checks += required_checks("required", f["required"], text)
    checks += banned_checks("banned", f["banned"], text)
    checks += [(f"number_{n}", contains_term(text, n)) for n in f["numbers"]]
    return checks, [("word_count", wc)]


def verify_reply(f, cand):
    text = cand.get("text", "")
    wc = len(words(text))
    answers = required_checks("answer", f["required"], text)
    checks = [("word_count_range", f["word_min"] <= wc <= f["word_max"])]
    checks += answers
    checks += banned_checks("banned", f["banned"], text)
    checks += required_checks("commit", f["commit"], text)
    answered = sum(1 for _, ok in answers if ok)
    checks.append(("all_questions_answered", answered == f["questions"]))
    return checks, [("word_count", wc), ("questions_answered", answered)]


def verify_edit(f, cand):
    text = cand.get("text", "")
    ops = word_edit_ops(f["source"], text)
    checks = [
        ("matches_expected", squash(text) == squash(f["expected"])),
        ("minimal_edit", ops <= f["max_edits"]),
    ]
    checks += [(f"protected_{p}", contains_term(text, p)) for p in f["protected"]]
    return checks, [("edits_made", ops), ("word_count", len(words(text)))]


VERIFIERS = {
    "t_rewrite": verify_rewrite,
    "t_extract": verify_extract,
    "t_summary": verify_summary,
    "t_lipogram": verify_lipogram,
    "t_reply": verify_reply,
    "t_edit": verify_edit,
}


if __name__ == "__main__":
    run_fixture_verifiers(VERIFIERS, FIXTURES)
