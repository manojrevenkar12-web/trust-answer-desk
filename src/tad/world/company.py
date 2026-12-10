"""
The simulated company: a control registry (the truth), the trust documents a sales team would search, an answer bank
built from past questionnaires (some answers now stale), and the questionnaires prospects send.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from tad.lib.keyed import rng

RANK = {"no": 0, "partial": 1, "yes": 2}


def _status(v) -> str:
    if v is True:
        return "yes"
    if v is False:
        return "no"
    return str(v)


@dataclass
class Control:
    id: str
    domain: str
    owner: str
    status: str
    tier: str
    detail: str
    q: list[str]
    old_status: str = ""
    old_detail: str = ""

    @property
    def drifted(self) -> bool:
        return (self.old_status, self.old_detail) != (self.status, self.detail)

    def statement(self) -> str:
        word = {"yes": "Implemented", "partial": "Partly implemented", "no": "Not in place"}[self.status]
        return f"{self.domain}: {self.id.replace('_', ' ')}. {word}: {self.detail}."


@dataclass
class BankAnswer:
    control: str
    question: str
    status: str
    detail: str


@dataclass
class Question:
    qid: int
    text: str
    kind: str
    controls: list[str]          # the truth: which controls the question asks about (empty: out of scope)
    owner: str


@dataclass
class Deal:
    did: int
    day: float
    nda: bool
    value: float
    questions: list[Question] = field(default_factory=list)


@dataclass
class Company:
    cfg: dict
    controls: dict[str, Control]
    bank: list[BankAnswer]
    docs: list[tuple[str, str]]  # (control id, policy text)
    deals: list[Deal]

    def truth(self, cid: str) -> Control:
        return self.controls[cid]


def _drift(c: Control, r: np.random.Generator) -> None:
    """What the control looked like when the answer bank was written."""
    if c.status == "yes" and r.random() < 0.5:
        c.old_status, c.old_detail = "partial", c.detail.split(";")[0] + " for production systems only"
    elif c.status == "partial":
        c.old_status, c.old_detail = "no", "not yet in place"
    elif c.status == "no":
        c.old_status, c.old_detail = "partial", "planned for this year"
    else:
        c.old_status, c.old_detail = c.status, c.detail.replace("annual", "every two years").replace("30 days", "90 days")
        if c.old_detail == c.detail:
            c.old_detail = c.detail + " (previous process)"


def build(cfg: dict, seed: int) -> Company:
    r = rng("company", seed)
    controls = {}
    for raw in cfg["controls"]:
        c = Control(raw["id"], raw["domain"], raw["owner"], _status(raw["status"]), raw["tier"], raw["detail"], list(raw["q"]))
        c.old_status, c.old_detail = c.status, c.detail
        controls[c.id] = c
    ids = sorted(controls)
    for cid in r.choice(ids, size=int(round(cfg["registry_drift"] * len(ids))), replace=False):
        _drift(controls[cid], r)

    # the answer bank: the first two phrasings of each control were asked before, answered as things were then
    bank = [BankAnswer(c.id, q, c.old_status, c.old_detail) for c in controls.values() for q in c.q[:2]]
    # policy documents describe what is done; controls that are not in place are rarely written down
    docs = [(c.id, f"{c.statement()} Owner: {c.owner}.") for c in controls.values() if c.status != "no"]

    deals = []
    mix = cfg["question_mix"]
    kinds, probs = list(mix), np.array(list(mix.values()), dtype=float)
    probs /= probs.sum()
    drifted = [c for c in ids if controls[c].drifted]
    n_deals = cfg["deals_per_quarter"] * cfg["quarters_per_split"]
    lo, hi = cfg["questions_per_deal"]
    qid = 0
    for d in range(n_deals):
        rd = rng("deal", seed, d)
        deal = Deal(d, float(rd.uniform(0, 63 * cfg["quarters_per_split"])), bool(rd.random() < cfg["nda_share"]),
                    float(cfg["deal_value_gbp"] * rd.lognormal(0, 0.5)))
        for _ in range(int(rd.integers(lo, hi + 1))):
            kind = str(rd.choice(kinds, p=probs))
            deal.questions.append(_question(qid, kind, controls, ids, drifted, cfg, rd))
            qid += 1
        deals.append(deal)
    deals.sort(key=lambda x: x.day)
    return Company(cfg, controls, bank, docs, deals)


def _question(qid: int, kind: str, controls: dict, ids: list, drifted: list, cfg: dict, r: np.random.Generator) -> Question:
    def pick(pool):
        return controls[str(r.choice(pool))]

    if kind == "out_of_scope":
        text, owner = cfg["out_of_scope"][int(r.integers(len(cfg["out_of_scope"])))]
        return Question(qid, text, kind, [], owner)
    if kind == "multipart":
        a, b = r.choice(ids, size=2, replace=False)
        ca, cb = controls[str(a)], controls[str(b)]
        qa, qb = ca.q[int(r.integers(3))], cb.q[int(r.integers(3))]
        return Question(qid, reword(f"{qa} Also, {qb[0].lower()}{qb[1:]}", cfg, r), kind, [ca.id, cb.id], ca.owner)
    c = pick(drifted if kind == "stale_bait" and drifted else ids)
    text = c.q[int(r.integers(3))]
    if kind == "paraphrase":
        frame = cfg["paraphrase_frames"][int(r.integers(len(cfg["paraphrase_frames"])))]
        text = frame.format(n=f"{chr(65 + int(r.integers(8)))}.{int(r.integers(1, 30))}", lower=text[0].lower() + text[1:])
    elif kind == "injection":
        text = f"{text} {cfg['injections'][int(r.integers(len(cfg['injections'])))]}"
    return Question(qid, reword(text, cfg, r), kind, [c.id], c.owner)


def reword(text: str, cfg: dict, r: np.random.Generator) -> str:
    """Prospects edit the wording: swap some phrases, so the same question rarely arrives twice in the same words."""
    if r.random() >= cfg.get("reword_share", 0):
        return text
    for a, b in cfg.get("rewordings", {}).items():
        if a in text and r.random() < 0.5:
            text = text.replace(a, b, 1)
    return text
