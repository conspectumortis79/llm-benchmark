import difflib
import re


def words(text):
    return text.split()


def sentences(text):
    return [s for s in re.split(r"[.!?]+", text) if s.strip()]


def word_edit_ops(a, b):
    sm = difflib.SequenceMatcher(None, words(a), words(b))
    return sum(max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != "equal")
