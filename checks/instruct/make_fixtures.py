import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from textutil import acrostic, count_word, number_tokens, sentences, words
from verify_common import write_fixture_files

OUT = Path(__file__).resolve().parent

STACK_SENTENCES = [
    "Budget approval confirms 2350 euros for the upcoming team meetup.",
    "Up to 14 guests attend the planned event at Dock.",
    "Invitations go out on 2026-03-01 to every single confirmed participant.",
    "Lunch is served at 12:30 in the main hall today.",
    "Doors open at 18:30 and the evening program starts promptly.",
]
STACK_REF = " ".join(STACK_SENTENCES)

COND_SENTENCES = [
    "The budget is 2350 euros for 14 guests.",
    "The venue is Dock 12 in the harbor district.",
    "Alex owns the confirmation and the final sign-off.",
    "The start time is 18:30 on 2026-03-04.",
    "Earlier figures are void and nothing is cancelled.",
    "All details are now confirmed.",
]
COND_REF = " ".join(COND_SENTENCES)

JSON_TITLE = "Quarterly order summary for client"
JSON_ITEMS = [
    {"name": "Widget", "qty": 2, "price": 10.0},
    {"name": "Gadget", "qty": 3, "price": 5.5},
    {"name": "Sprocket", "qty": 1, "price": 20.0},
    {"name": "Flange", "qty": 4, "price": 2.25},
]
JSON_TOTAL = round(sum(i["qty"] * i["price"] for i in JSON_ITEMS), 2)
JSON_ANSWER = {"title": JSON_TITLE, "items": JSON_ITEMS, "total": JSON_TOTAL}

POS_PARAGRAPHS = [
    "Overview of the plan: the meetup brings 14 guests to Dock 12 with a budget of 2350 euros and a clear schedule.",
    "Schedule for the day: doors open at 18:30 and the program starts promptly at 19:00 in the main hall.",
    "Owners of the tasks: alex confirms the room and jo handles the catering for all guests.",
]
POS_REF = "\n\n".join(POS_PARAGRAPHS)
POS_THE_COUNT = sum(count_word(p, "the") for p in POS_PARAGRAPHS)

LIPO_SENTENCES = [
    "Calm aid is our goal.",
    "A sorry miss on our part.",
    "Lost goods bring harm.",
    "May I ask for cash back?",
]
LIPO_REF = " ".join(LIPO_SENTENCES)

assert acrostic(STACK_REF) == "BUILD"
assert all(len(words(s)) == 10 for s in STACK_SENTENCES)
assert all(len(number_tokens(s)) == 1 for s in STACK_SENTENCES)
assert sentences(COND_REF)[0].split()[0] == "The"
assert sentences(COND_REF)[-1].split()[-1] == "confirmed"
assert "e" not in LIPO_REF.lower()
assert acrostic(LIPO_REF) == "CALM"
assert len(words(JSON_TITLE)) == 5

FIXTURES = {
    "if_stack": {
        "exact_words": len(words(STACK_REF)), "exact_sentences": 5, "words_per_sentence": 10,
        "acrostic": "BUILD", "numbers_per_sentence": 1,
        "required": ["2350", "14", "2026-03-01", "12:30", "18:30"], "banned": ["hey", "pls", "cheers"],
    },
    "if_conditional": {
        "exact_sentences": 6, "first_word": "The", "last_word": "confirmed", "word_min": 35, "word_max": 80,
        "required": ["2350", "14", "Dock 12", "Alex", "18:30", "2026-03-04"], "banned": ["1800", "2400", "HafenCity"],
    },
    "if_json": {
        "title_words": 5, "items_count": 4, "names": ["Widget", "Gadget", "Sprocket", "Flange"],
        "banned_title": ["urgent", "free"],
    },
    "if_positional": {
        "paragraph_count": 3, "paragraph_words": [len(words(p)) for p in POS_PARAGRAPHS],
        "paragraph_starts": ["Overview", "Schedule", "Owners"], "the_count": POS_THE_COUNT,
        "banned": ["1800", "HafenCity"],
    },
    "if_lipogram": {
        "forbidden_letters": ["e"], "acrostic": "CALM", "exact_sentences": 4, "word_min": 18, "word_max": 30,
        "required": ["cash back", "sorry"], "banned": ["idiot", "angry"],
    },
}

REFERENCES = {
    "if_stack": {"steps": [{"metric": "word_count", "value": len(words(STACK_REF))}, {"metric": "sentence_count", "value": len(sentences(STACK_REF))}], "answer": {"text": STACK_REF}},
    "if_conditional": {"steps": [{"metric": "word_count", "value": len(words(COND_REF))}, {"metric": "sentence_count", "value": len(sentences(COND_REF))}], "answer": {"text": COND_REF}},
    "if_json": {"steps": [{"metric": "item_count", "value": len(JSON_ITEMS)}, {"metric": "total", "value": JSON_TOTAL}], "answer": JSON_ANSWER},
    "if_positional": {"steps": [{"metric": "paragraph_count", "value": len(POS_PARAGRAPHS)}, {"metric": "word_count", "value": len(words(POS_REF))}], "answer": {"text": POS_REF}},
    "if_lipogram": {"steps": [{"metric": "word_count", "value": len(words(LIPO_REF))}, {"metric": "sentence_count", "value": len(sentences(LIPO_REF))}], "answer": {"text": LIPO_REF}},
}

if __name__ == "__main__":
    write_fixture_files(OUT, FIXTURES, REFERENCES)
    print("instruct fixtures + references geschrieben")
    print("stack words:", FIXTURES["if_stack"]["exact_words"], "pos paragraph_words:", FIXTURES["if_positional"]["paragraph_words"], "the_count:", POS_THE_COUNT, "json total:", JSON_TOTAL)
