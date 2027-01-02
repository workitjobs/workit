"""A very large Story bank, cut in code to the whole stories an essays.plan v3 form asks about (KAN-1088).

Most application questions name no topic ("your proudest accomplishment"). Then every story is a candidate, only the
planner can choose, and the whole bank is sent. Only the request's own bank takes part.
"""

import math
import re
from collections import Counter

# Characters of the numbered bank. Below it a cut saves about 200 tokens a form, and risks the best story.
LARGE_BANK = 8000
SHARE = 0.7  # of the stories' text
_HEADING = re.compile(r"(?m)(?=^\[\d+\] ## )")
_LINE = re.compile(r"^\[(\d+)\] (.*)")
_ALWAYS = ("education", "skills", "answered during applications", "added while reviewing answers", "own essays",
           "own answers", "own answers, word for word")
# Words that name no topic: function words, those in 3% or more of the real questions in
# apply-agent/tests/fixtures/answer-types.csv, and those of a form's own instructions ("Limit 200 characters").
# Matched on, "one" and "two" picked stories by luck, and "limit" picked a story about rate limits.
GENERIC = frozenset({
    "about", "additional", "ai", "an", "and", "answer", "any", "anything", "are", "as", "at", "be", "briefly",
    "build", "built", "by", "career", "character", "characters", "company", "data", "describe", "description",
    "did", "do", "else", "exceptional", "excites", "experience", "favorite", "for", "from", "had", "has",
    "have", "how", "if", "in", "information", "interested", "interests", "internship", "into", "is", "it",
    "job", "join", "know", "like", "limit", "max", "maximum", "minimum", "most", "not", "of", "on", "one", "or",
    "our", "personal", "please", "project", "projects", "proud", "provide", "question", "questions", "re",
    "research", "role", "sentences", "share", "something", "specific", "technical", "tell", "that", "the",
    "their", "them", "they", "thing", "this", "time", "to", "tools", "two", "us", "use", "ve", "want", "was",
    "we", "were", "what", "when", "where", "which", "who", "why", "with", "words", "work", "worked", "working",
    "would", "you", "your",
})


def _words(text: str) -> Counter[str]:
    text = re.sub(r"(?m)^\[f?\d+\] ", "", text)
    return Counter(w for w in re.findall(r"\w+[+#]*", text.casefold())
                   if len(w) > 1 and not w.isdigit() and w not in GENERIC)


def _overlaps(query: Counter[str], stories: list[Counter[str]]) -> list[float]:
    """BM25 of `query` over the stories: a word few stories use counts most, a long story gains nothing by its length."""
    average = sum(s.total() for s in stories) / len(stories) or 1
    scores = [0.0] * len(stories)
    for word in query:
        uses = sum(word in s for s in stories)
        rare = math.log(1 + (len(stories) - uses + 0.5) / (uses + 0.5))
        for i, s in enumerate(stories):
            scores[i] += rare * s[word] * 2.2 / (s[word] + 0.3 + 0.9 * s.total() / average)
    return scores


def shortlist(sources: str, questions: list[str]) -> str:
    """`sources` with a large bank cut to the stories nearest each question, their line IDs kept. A story is never cut
    into lines: its best evidence often shares no word with the question. All of it when the bank isn't large, or a
    question names nothing a story tells."""
    before, start, rest = sources.partition("<story_bank>")
    bank, end, after = rest.partition("</story_bank>")
    if not end or len(bank) <= LARGE_BANK or "<story_bank>" in after:
        return sources
    sections = _HEADING.split(bank)
    stories = []
    for i, section in enumerate(sections):
        heading = _LINE.match(section)
        title = heading[2][3:].strip().casefold() if heading and heading[2].startswith("## ") else ""
        if title and not title.endswith(_ALWAYS):  # text under no heading always stays
            stories.append(i)
    if not stories:
        return sources
    words = [_words(sections[i]) for i in stories]
    ranks = []
    for question in questions:
        scores = dict(zip(stories, _overlaps(_words(question), words), strict=True))
        if not any(scores.values()):
            return sources
        ranks.append(sorted(stories, key=scores.__getitem__, reverse=True))
    # Each question's nearest story, then each one's next, until the share is reached.
    left, chosen = SHARE * sum(len(sections[i]) for i in stories), set()
    for place, tier in enumerate(zip(*ranks, strict=True)):
        for i in tier:
            if i not in chosen and (place == 0 or left > 0):
                chosen.add(i)
                left -= len(sections[i])
    return before + start + "".join(s for i, s in enumerate(sections) if i in chosen or i not in stories) + end + after
