"""The one text layer (C-20, step 66): how the one assistant's intent model and its index read a
message -- one normaliser, one tokeniser, one stop-word list.

The parts each read text their own way: the record's index (index.STOP, index.stem), the
navigator's overlap words (navigation.words), the corpus's tokeniser, and the training's. Those stay
as they are, because what they measured was measured with them; everything the one assistant adds
reads through here. The stop words are the two lists the parts keep, together, and the stemmer is
the record index's own.
"""

from __future__ import annotations

import re
import unicodedata

from shironeko.assistant.index import STOP as INDEX_STOP
from shironeko.assistant.index import stem
from shironeko.assistant.navigation import _STOP as NAVIGATOR_STOP

STOP = frozenset(INDEX_STOP) | frozenset(NAVIGATOR_STOP)
_QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"'})
_TOKEN = re.compile(r"[a-z0-9]+(?:[-_.][a-z0-9]+)*")


def normalise(text: str) -> str:
    """One form for every message: compatibility characters folded, quotes straightened, lower
    case, runs of space made one."""
    t = unicodedata.normalize("NFKC", str(text)).translate(_QUOTES).lower()
    return re.sub(r"\s+", " ", t).strip()


def tokens(text: str) -> list[str]:
    """Words and ids as written: 'INV-0042' and 'ar_2026.csv' stay whole."""
    return _TOKEN.findall(normalise(text))


def content_words(text: str) -> list[str]:
    """The words that carry meaning: no stop words, no bare numbers, each lightly stemmed."""
    return [stem(t) for t in tokens(text) if t not in STOP and not t.replace(".", "").isdigit()]


__all__ = ["STOP", "content_words", "normalise", "stem", "tokens"]
