import datetime as dt
import json
from pathlib import Path

from text_metrics import sentences, word_edit_ops, words

REWRITE_SOURCE = (
    "hey alex!! the meetup moved from 12 to 15 people, budget is 2400 euros not 1800, "
    "venue stays at HafenCity 12, start 18:30 not 19:00. pls dont tell max yet, he gets "
    "back on 2026-03-04. cheers jo"
)
REWRITE_REF = (
    "Meetup announcement: 15 participants attend today, as confirmed by jo. "
    "Each guest arrives at HafenCity 12 when clocks show noon. "
    "Every detail stays fixed until Max returns on 2026-03-04 exactly. "
    "The venue remains unchanged; start is 18:30, please share widely. "
    "Until 2026-03-04, keep Max uninformed about plans, as agreed earlier. "
    "Planning baseline: budget 2400 euros covers all guests fully now."
)

SIGNOFF = dt.date(2026, 3, 4)
CONFIRM = SIGNOFF - dt.timedelta(days=2)
LOCK = CONFIRM + dt.timedelta(days=7)

EXTRACT_MESSAGES = [
    {"from": "jo", "text": "kickoff: headcount 12, budget 1800 EUR, start 19:00, venue HafenCity 12."},
    {"from": "alex", "text": "update: headcount now 15 and budget raised to 2400 EUR."},
    {"from": "jo", "text": "correction: two guests dropped, headcount 14. budget trimmed to 2350 EUR."},
    {"from": "max", "text": "venue change: HafenCity is out, we use Dock 12 now. start moves to 18:30."},
    {"from": "jo", "text": "sign-off meeting is 2026-03-04. confirm deadline is two days before sign-off."},
    {"from": "alex", "text": "room lock happens one week after the confirm deadline. I own the confirmation."},
    {"from": "max", "text": "so owner is alex now, not jo? and nothing cancelled?"},
    {"from": "jo", "text": "yes owner alex, nothing cancelled. all earlier figures are void."},
    {"from": "alex", "text": "cost model: 150 EUR per person, total cost = headcount * 150. vip count = headcount - 10."},
    {"from": "jo", "text": "review meeting is three days after the room lock date."},
]
EXTRACT_TRUTH = {
    "headcount": 14,
    "budget_eur": 2350,
    "venue": "Dock 12",
    "start_time": "18:30",
    "signoff_date": SIGNOFF.isoformat(),
    "confirm_deadline": CONFIRM.isoformat(),
    "lock_date": LOCK.isoformat(),
    "owner": "alex",
    "cancelled": False,
    "total_cost_eur": 14 * 150,
    "vip_count": 14 - 10,
    "review_date": (LOCK + dt.timedelta(days=3)).isoformat(),
}

SUMMARY_SOURCE = (
    "Final planning note: the meetup headcount is 14 after two guests dropped, and the "
    "approved budget is 2350 euros after trimming. The venue moved to Dock 12 and the start "
    "time is 18:30. Alex owns the confirmation, due two days before the sign-off meeting on "
    "2026-03-04, and the room lock follows one week after that deadline. Earlier figures "
    "(15 guests, 2400 euros, HafenCity 12, 19:00 start) are void. Nothing is cancelled."
)
SUMMARY_REF = (
    "Budget is 2350 euros for 14 guests. "
    "Alex owns venue Dock 12 at 18:30. "
    "Deadline to confirm is 2026-03-02; sign-off 2026-03-04; lock 2026-03-09."
)

LIPO_SOURCE = (
    "this is RIDICULOUS!!! order 4711 from 2026-02-11 arrived broken and you charge 89.90 for "
    "trash. you people are idiot clowns, I will NEVER buy again, refund NOW or I sue!!!"
)
LIPO_REF = (
    "Sir, I am sorry: ID 4711, paid 89.90, was bad on 2026-02-11. "
    "My apology: I own my miss. I ask for cash back in 48 hours, or a swap. "
    "I applaud your aid."
)

REPLY_THREAD = [
    {"from": "max", "text": "before I fly back: final budget? final headcount? sign-off date? venue? and who confirms by when?"},
    {"from": "jo", "text": "alex answers all five in one reply using the FINAL figures, and commits to the confirm deadline."},
    {"from": "max", "text": "ignore the first numbers I quoted earlier, they changed twice."},
]
REPLY_REF = (
    "Hi Max, final numbers: budget 2350 euros, 14 guests, sign-off 2026-03-04, venue Dock 12 "
    "at 18:30. I will confirm by 2026-03-02 and lock the room by 2026-03-09. Earlier figures "
    "are void; nothing is cancelled. See you at the dock."
)

EDIT_SOURCE = (
    "The meet up on 2026-03-04 start at 18:30 in Dock 12. Their are 14 participant and the "
    "budget is 2350 euro. Alex will confirm by 2026-03-02, nothing is cancel, and the lock "
    "date are 2026-03-09."
)
EDIT_EXPECTED = (
    "The meetup on 2026-03-04 starts at 18:30 in Dock 12. There are 14 participants and the "
    "budget is 2350 euros. Alex will confirm by 2026-03-02, nothing is cancelled, and the lock "
    "date is 2026-03-09."
)


FIXTURES = {
    "t_rewrite": {
        "source": REWRITE_SOURCE,
        "exact_words": 60, "exact_sentences": 6, "words_per_sentence": 10,
        "acrostic": "MEETUP", "numbers_per_sentence": 1,
        "required": ["announcement", "budget", "venue"],
        "banned": ["hey", "pls", "cheers", "1800", "19:00"],
        "numbers": ["15", "2400", "18:30", "2026-03-04"],
        "entities": ["HafenCity", "Max"],
    },
    "t_extract": {"messages": EXTRACT_MESSAGES, "truth": EXTRACT_TRUTH},
    "t_summary": {
        "source": SUMMARY_SOURCE, "exact_sentences": 3, "max_words_per_sentence": 18, "max_words": 50,
        "required": ["2350", "14", "Dock 12", "18:30", "2026-03-02", "2026-03-04", "2026-03-09", "Alex"],
        "banned": ["1800", "2400", "19:00", "HafenCity"],
        "sentence_keywords": ["budget", "venue", "deadline"],
    },
    "t_lipogram": {
        "source": LIPO_SOURCE, "forbidden_letters": ["e", "t"], "word_min": 30, "word_max": 45,
        "required": ["apology", "cash back", "in 48 hours"],
        "banned": ["idiot", "clowns", "never", "!!!", "ridiculous"],
        "numbers": ["4711", "2026-02-11", "89.90"],
    },
    "t_reply": {
        "thread": REPLY_THREAD, "word_min": 35, "word_max": 50,
        "required": ["2350", "14", "2026-03-04", "Dock 12", "2026-03-02"],
        "banned": ["maybe", "probably", "I think", "1800", "2400", "15 guests"],
        "commit": ["will confirm by 2026-03-02"],
        "questions": 5,
    },
    "t_edit": {"source": EDIT_SOURCE, "expected": EDIT_EXPECTED, "max_edits": 8,
               "protected": ["2026-03-04", "18:30", "2350", "2026-03-02", "2026-03-09"]},
}

REFERENCES = {
    "t_rewrite": {"steps": [
        {"metric": "word_count", "value": len(words(REWRITE_REF))},
        {"metric": "sentence_count", "value": len(sentences(REWRITE_REF))},
    ], "answer": {"text": REWRITE_REF}},
    "t_extract": {"steps": [
        {"metric": "field_count", "value": len(EXTRACT_TRUTH)},
    ], "answer": {"fields": EXTRACT_TRUTH}},
    "t_summary": {"steps": [
        {"metric": "word_count", "value": len(words(SUMMARY_REF))},
        {"metric": "sentence_count", "value": len(sentences(SUMMARY_REF))},
    ], "answer": {"text": SUMMARY_REF}},
    "t_lipogram": {"steps": [
        {"metric": "word_count", "value": len(words(LIPO_REF))},
    ], "answer": {"text": LIPO_REF}},
    "t_reply": {"steps": [
        {"metric": "word_count", "value": len(words(REPLY_REF))},
        {"metric": "questions_answered", "value": 5},
    ], "answer": {"text": REPLY_REF}},
    "t_edit": {"steps": [
        {"metric": "edits_made", "value": word_edit_ops(EDIT_SOURCE, EDIT_EXPECTED)},
        {"metric": "word_count", "value": len(words(EDIT_EXPECTED))},
    ], "answer": {"text": EDIT_EXPECTED}},
}

if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    (here / "fixtures.json").write_text(json.dumps(FIXTURES, indent=2, ensure_ascii=False) + "\n")
    (here / "reference_answers.json").write_text(json.dumps(REFERENCES, indent=2, ensure_ascii=False) + "\n")
    print("texting fixtures (hard) + references geschrieben")
    for tid, ref in REFERENCES.items():
        text = ref["answer"].get("text", "")
        print(tid, "words:", len(words(text)) or len(ref["answer"].get("fields", {})), "sentences:", len(sentences(text)))
