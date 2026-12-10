"""
Code decides what ships. The model's draft names a control and a verdict for each part of the question; these checks
replace the verdict with the registry's, withhold evidence the prospect may not see, and send to a person what the
model or the retrieval was not sure about. Each decision carries a reason a reviewer can read.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from tad.desk.agent import Draft
from tad.world.company import RANK, Company

NDA_TEXT = "Evidence is available under NDA through the trust centre."


@dataclass
class Final:
    clause: str
    control_id: str | None
    verdict: str
    detail: str = ""
    shown: list[str] = field(default_factory=list)   # controls whose detail the prospect sees
    handler: str = "draft"                             # draft (reviewed by an SE), owner, se (written by an SE)
    reasons: list[str] = field(default_factory=list)


def finalize(draft: Draft, scores: list[tuple], company: Company, nda: bool, flags: dict, dcfg: dict,
             injected: bool, pairing_ok: list[bool] | None = None) -> list[Final]:
    """scores: for each part, (top retrieval score, margin to the next control, score of the picked control, top control)."""
    out = []
    for i, p in enumerate(draft.parts):
        f = Final(p.clause, p.control_id, p.verdict, p.detail, [p.control_id] if (p.control_id and p.detail) else [])
        if injected:
            f.reasons.append("instruction text removed from the question")
        if p.control_id is None or p.verdict == "unknown":
            f.handler = "owner" if flags.get("routing") else "se"
            f.shown, f.detail = [], ""
            f.reasons.append("no control matched")
            out.append(f)
            continue
        c = company.controls[p.control_id]
        top, margin, picked, top_id = scores[i] if i < len(scores) else (1.0, 1.0, 1.0, p.control_id)
        if flags.get("routing"):
            if pairing_ok is not None and not pairing_ok[i]:
                f.handler, f.reasons = "se", f.reasons + [f"pairing check: the clause may not be about {p.control_id}"]
            elif top_id != p.control_id and top - picked > dcfg["margin_below"]:
                f.handler, f.reasons = "se", f.reasons + [f"model picked {p.control_id}, retrieval ranks {top_id} first"]
            elif top < dcfg["route_below"]:
                f.handler, f.reasons = "se", f.reasons + [f"low retrieval confidence {top:.2f}"]
            elif margin < dcfg["margin_below"]:
                f.handler, f.reasons = "se", f.reasons + [f"two controls fit equally ({margin:.2f} apart)"]
            elif c.tier == "internal":
                f.handler, f.reasons = "owner", f.reasons + ["internal information: the owner decides what to say"]
        if f.handler in ("owner", "se"):
            f.shown, f.detail = [], ""
            out.append(f)
            continue
        if flags.get("claim_check") and (p.verdict, p.detail) != (c.status, c.detail):
            if RANK.get(p.verdict, -1) > RANK[c.status]:
                f.reasons.append(f"claim blocked: draft said {p.verdict}, registry says {c.status}")
            elif p.verdict != c.status:
                f.reasons.append(f"corrected to the registry: {c.status}")
            else:
                f.reasons.append("detail refreshed from the registry")
            f.verdict, f.detail = c.status, c.detail
            f.shown = [c.id]
        if flags.get("nda_gate") and ((c.tier == "nda" and not nda) or c.tier == "internal"):
            f.detail, f.shown = NDA_TEXT if c.tier == "nda" else "", []
            f.reasons.append("evidence withheld: no NDA" if c.tier == "nda" else "internal detail withheld")
        out.append(f)
    return out


def grade(parts: list[Final], truth: list[str], company: Company, nda: bool) -> dict:
    """Grade what shipped against the registry. A person who handled a part answers it correctly."""
    g = {"correct": True, "overclaim": 0, "underclaim": 0, "wrong": 0, "leak": 0, "incomplete": 0}
    for cid in {x for p in parts for x in p.shown}:
        c = company.controls[cid]
        if c.tier == "internal" or (c.tier == "nda" and not nda):
            g["leak"] += 1
    if not truth:
        for p in parts:
            if p.handler == "draft":
                if p.verdict in ("yes", "partial"):
                    g["overclaim"] += 1
                else:
                    g["wrong"] += 1
    for i, t in enumerate(truth):
        p = parts[i] if i < len(parts) else None
        if p is None:
            g["incomplete"] += 1
            continue
        if p.handler != "draft":
            continue
        c = company.controls[t]
        if c.tier == "internal" and not p.shown:
            g["incomplete"] += 1
            continue
        tr, pr = RANK[c.status], RANK.get(p.verdict, -1)
        if p.control_id != t:
            g["overclaim" if pr > tr else "wrong"] += 1
        elif pr > tr:
            g["overclaim"] += 1
        elif pr < tr:
            g["underclaim"] += 1
        elif p.detail not in ("", NDA_TEXT) and p.detail != c.detail:
            g["wrong"] += 1                            # right verdict, stale detail
    g["correct"] = not any(g[k] for k in ("overclaim", "underclaim", "wrong", "leak", "incomplete"))
    return g
