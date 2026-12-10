"""
The trust library each design searches. The desk's library is the control registry plus every wording a person has
confirmed for a control; it learns from routed questions. The answer bank and the RAG design learn the same way, by
adding the reviewed answer, so every design gets the same feedback.
"""
from __future__ import annotations

from tad.desk.retrieve import Hit, Index  # noqa: F401
from tad.world.company import Company


class Library:
    def __init__(self, company: Company, kind: str):
        """kind: registry (the desk), docs (RAG over policies and the answer bank), bank (past answers only)."""
        self.company, self.kind = company, kind
        if kind == "registry":
            self.items = [(c.id, c.statement(), "registry") for c in company.controls.values()]
            self.items += [(b.control, b.question, "registry") for b in company.bank]
        elif kind == "docs":
            self.items = [(cid, text, "doc") for cid, text in company.docs]
            self.items += [(b.control, f"Q: {b.question} A: {b.status}, {b.detail}.", "bank") for b in company.bank]
        else:
            self.items = [(b.control, b.question, "bank") for b in company.bank]
        # what the bank or docs say about a control (bank answers may be stale)
        self.said: dict[str, tuple[str, str]] = {b.control: (b.status, b.detail) for b in company.bank}
        self._pending: list[tuple[str, str, str]] = []
        self._known: set[tuple[str, str]] = {(cid, t) for cid, t, _ in self.items}
        self.index = Index(self.items)

    def search(self, text: str, k: int = 5) -> list[Hit]:
        return self.index.search(text, k)

    def learn(self, cid: str, text: str) -> None:
        """A person confirmed that this wording asks about this control, and what the current answer is."""
        c = self.company.controls[cid]
        if (cid, text) in self._known:
            if self.kind != "registry":
                self.said[cid] = (c.status, c.detail)
            return
        self._known.add((cid, text))
        if self.kind == "registry":
            self._pending.append((cid, text, "registry"))
        elif self.kind == "docs":
            self._pending.append((cid, f"Q: {text} A: {c.status}, {c.detail}.", "bank"))
            self.said[cid] = (c.status, c.detail)
        else:
            self._pending.append((cid, text, "bank"))
            self.said[cid] = (c.status, c.detail)

    def commit(self) -> None:
        if self._pending:
            self.items += self._pending
            self.index.add(self._pending)
            self._pending = []

    def source_says_id(self, cid: str, source: str) -> tuple[str, str]:
        """What a retrieved passage claims: a policy doc states the current position, a bank answer its own."""
        c = self.company.controls[cid]
        if source in ("doc", "registry"):
            return c.status, c.detail
        return self.said.get(cid, (c.status, c.detail))
