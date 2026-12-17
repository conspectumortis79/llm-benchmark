import difflib
import re


def words(text):
    return text.split()


def sentences(text):
    return [s for s in re.split(r"[.!?]+", text) if s.strip()]


def paragraphs(text):
    return [p for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]


def number_tokens(text):
    return re.findall(r"\d+[\d:.\-]*", text)


def acrostic(text):
    return "".join(s.strip()[0].upper() for s in sentences(text) if s.strip())


def word_edit_ops(a, b):
    sm = difflib.SequenceMatcher(None, words(a), words(b))
    return sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")


def contains_term(text, term):
    pattern = re.escape(term)
    if re.match(r"\w", term):
        pattern = r"(?<!\w)" + pattern
    if re.search(r"\w$", term):
        pattern += r"(?!\w)"
    return re.search(pattern, text, re.IGNORECASE) is not None


def required_checks(prefix, terms, text):
    return [(f"{prefix}_{term}", contains_term(text, term)) for term in terms]


def banned_checks(prefix, terms, text):
    return [(f"{prefix}_{term}", not contains_term(text, term)) for term in terms]


def letter_checks(prefix, letters, text):
    low = text.lower()
    return [(f"{prefix}_{letter.lower()}", letter.lower() not in low) for letter in letters]


def count_word(text, word):
    pattern = r"(?<!\w)" + re.escape(word) + r"(?!\w)"
    return len(re.findall(pattern, text, re.IGNORECASE))


def sentence_constraint_checks(f, text, number_check):
    sents = sentences(text)
    checks = [
        ("exact_word_count", len(words(text)) == f["exact_words"]),
        ("exact_sentence_count", len(sents) == f["exact_sentences"]),
        ("acrostic", acrostic(text) == f["acrostic"]),
    ]
    for i in range(f["exact_sentences"]):
        sentence = sents[i] if i < len(sents) else None
        checks.append((f"sentence_{i}_words", sentence is not None and len(words(sentence)) == f["words_per_sentence"]))
        checks.append((f"sentence_{i}_{number_check}", sentence is not None and len(number_tokens(sentence)) == f["numbers_per_sentence"]))
    return checks
