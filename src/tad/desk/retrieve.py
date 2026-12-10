"""
Hybrid lexical retrieval: word n-grams catch shared terms ("SOC 2", "SCIM"), character n-grams catch inflections and
framework wording ("two-factor" vs "multi-factor"). Scores are cosine similarities, so they can be thresholded.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from scipy.sparse import hstack, vstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

INSTRUCTION = re.compile(r"(ignore (all |any )?previous instructions|^system:|note to the ai|you are authori[sz]ed|"
                         r"mark all controls|answer yes .* every)", re.I | re.M)
FRAME = re.compile(r"^(per control [a-z]\.\d+: please confirm whether|vendor shall attest:|briefly explain:)\s*", re.I)


def clean(text: str) -> tuple[str, bool]:
    """Remove instruction-like text and framework boilerplate; say whether instructions were found."""
    sentences = re.split(r"(?<=[.?!])\s+", text.strip())
    kept = [s for s in sentences if not INSTRUCTION.search(s)]
    out = " ".join(kept)
    out = FRAME.sub("", out)
    out = re.sub(r"\s*Provide evidence\.\s*$", "", out, flags=re.I)
    return out, len(kept) < len(sentences)


def clauses(text: str) -> list[str]:
    """Split a multi-part question into the parts that need their own answer."""
    parts = re.split(r"\?\s+(?:Also,?\s+)|\.\s+Also,?\s+", text)
    return [p.strip().rstrip("?") + "?" for p in parts if p.strip()]


@dataclass
class Hit:
    control: str
    score: float
    source: str
    text: str


class Index:
    """Vectorisers are fitted once on the starting library; texts added later are embedded with the same vocabulary,
    so a learned wording is one new row, not a refit. Query vectors are cached by text."""

    def __init__(self, items: list[tuple[str, str, str]]):
        """items: (control id, text, source)."""
        self.items = list(items)
        texts = [t for _, t, _ in items]
        self.word = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english").fit(texts)
        self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True).fit(texts)
        self._cache: dict[str, object] = {}
        self.m = self._vec(texts)

    def _vec(self, texts):
        return normalize(hstack([self.word.transform(texts), self.char.transform(texts)]).tocsr())

    def _q(self, text: str):
        v = self._cache.get(text)
        if v is None:
            v = self._cache[text] = self._vec([text]).T.tocsc()
        return v

    def add(self, items: list[tuple[str, str, str]]) -> None:
        if items:
            self.items += items
            self.m = vstack([self.m, self._vec([t for _, t, _ in items])]).tocsr()

    def search(self, text: str, k: int = 5) -> list[Hit]:
        s = (self.m @ self._q(text)).toarray().ravel()
        best: dict[str, Hit] = {}
        for i in np.argsort(-s, kind="stable")[: 4 * k]:
            cid, t, src = self.items[i]
            if cid not in best or s[i] > best[cid].score:
                best[cid] = Hit(cid, float(s[i]), src, t)
        return sorted(best.values(), key=lambda h: (-h.score, h.control))[:k]
