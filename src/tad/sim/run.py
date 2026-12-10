"""
Run one design over every questionnaire of a split, in arrival order, with people, owners and a queue.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from tad.desk.agent import Deps, Draft, Part, draft_fast, verify_pairs
from tad.desk.checks import NDA_TEXT, Final, finalize, grade
from tad.desk.library import Library
from tad.desk.retrieve import clauses, clean
from tad.lib.keyed import tag, uniform
from tad.world.company import Company, Question


@dataclass
class QOut:
    deal: int
    qid: int
    kind: str
    grade: dict
    draft_grade: dict
    handler: str              # who produced the shipped answer: draft, owner, se
    se_min: float
    owner_min: float
    owner_delay: float
    model_gbp: float
    latency_s: float
    reasons: list[str] = field(default_factory=list)
    final: list[Final] = field(default_factory=list)


def _u(seed: int, *k) -> float:
    return float(uniform(tag("people", seed, *k)))


def owner_delay(seed: int, qid: int, cfg: dict) -> float:
    lo, hi = cfg["people"]["owner_delay_days"]
    return math.exp(math.log(lo) + _u(seed, "owner", qid) * (math.log(hi) - math.log(lo)))


def _bank_part(lib: Library, text: str) -> tuple[Final | None, float]:
    hits = lib.search(text, 1)
    if not hits:
        return None, 0.0
    h = hits[0]
    status, detail = lib.source_says_id(h.control, "bank")
    return Final(text, h.control, status, detail, [h.control]), h.score


def answer(design: str, flags: dict, q: Question, nda: bool, company: Company, lib: Library | None, cfg: dict, seed: int) -> QOut:
    P = cfg["people"]
    kind = flags["kind"]
    text, injected = clean(q.text)
    se = own = delay = model = lat = 0.0
    draft_g = None
    if kind == "manual":
        parts = []
        for i, t in enumerate(q.controls or [None]):
            c = company.controls.get(t) if t else None
            if c is None or c.tier == "internal":
                parts.append(Final(text, t, "", "", [], "owner"))
                continue
            status, detail = (c.old_status, c.old_detail) if _u(seed, "slip", q.qid, i) < P["manual_error"] else (c.status, c.detail)
            shown = [c.id] if (c.tier != "nda" or nda or _u(seed, "paste", q.qid, i) < P["manual_leak"]) else []
            parts.append(Final(text, c.id, status, detail if shown else NDA_TEXT, shown, "se"))
        se = P["minutes_manual"] * max(1, len(q.controls))
        g = grade([p if p.handler == "owner" else Final(p.clause, p.control_id, p.verdict, p.detail, p.shown, "draft") for p in parts],
                  q.controls, company, nda)
        draft_g = g
        handler = "owner" if any(p.handler == "owner" for p in parts) else "se"
    elif kind == "bank":
        part, score = _bank_part(lib, text)
        if part is not None and score >= cfg["answer_bank"]["reuse_threshold"] and len(clauses(text)) == 1:
            parts, handler = [part], "draft"
            se = P["minutes_review"]
        else:
            parts = [Final(text, t, "", "", [], "owner" if (not t or company.controls[t].tier == "internal") else "se")
                     for t in (q.controls or [None])]
            handler = "owner" if any(p.handler == "owner" for p in parts) else "se"
            se = P["minutes_manual"] * max(1, len(q.controls))
        g = draft_g = grade(parts, q.controls, company, nda)
    else:
        reg = flags["registry"]
        deps = Deps(lib, text if reg else q.text, reg, (seed, q.qid), cfg["model"], q.controls, cfg["desk"]["top_k"])
        draft: Draft = draft_fast(deps)
        scores = []
        for p in draft.parts:
            scores.append(part_scores(lib, p.clause, p.control_id, cfg["desk"]["top_k"]))
        parts = finalize(draft, scores, company, nda, flags, cfg["desk"], injected, verify_pairs(deps, draft) if reg else None)
        parts = _multipart(parts, deps, q, lib, cfg) if reg else parts
        draft_g = grade([Final(p.clause, p.control_id, p.verdict, p.detail, [p.control_id] if p.detail and p.control_id else [], "draft")
                         for p in draft.parts], q.controls, company, nda)
        m = cfg["model"]
        model = m["tokens_in"] / 1000 * m["gbp_per_1k_in"] + m["tokens_out"] / 1000 * m["gbp_per_1k_out"]
        if reg and m.get("verify"):
            model += len(draft.parts) * (m["verify_tokens_in"] / 1000 * m["gbp_per_1k_in"] + m["verify_tokens_out"] / 1000 * m["gbp_per_1k_out"])
        lo, hi = m["latency_s"]
        lat = lo + (hi - lo) * float(uniform(tag("latency", seed, q.qid)))
        handler = "owner" if any(p.handler == "owner" for p in parts) else ("se" if any(p.handler == "se" for p in parts) else "draft")
        se = P["minutes_review"] + P["minutes_manual"] * sum(p.handler == "se" for p in parts)
        g = grade(parts, q.controls, company, nda)
    if any(p.handler == "owner" for p in parts):
        own = P["minutes_owner"]
        delay = owner_delay(seed, q.qid, cfg)
    # review: an SE reads every drafted answer and catches some wrong ones
    if handler == "draft" and not g["correct"] and _u(seed, "review", q.qid) < P["review_catch"]:
        se += P["minutes_fix"]
        g = {**{k: 0 for k in g}, "correct": True, "caught": 1}
        handler = "fixed"
    reasons = [r for p in parts for r in p.reasons]
    return QOut(q.deal if hasattr(q, "deal") else -1, q.qid, q.kind, g, draft_g, handler, se, own, delay, model, lat, reasons, parts)


def part_scores(lib: Library, clause: str, picked: str | None, k: int) -> tuple[float, float, float, str | None]:
    """What the retrieval says about a drafted part: top score, margin to the next control, the picked control's score."""
    if not picked:
        return 0.0, 0.0, 0.0, None
    hits = lib.search(clause, k)
    top = hits[0].score if hits else 0.0
    nxt = hits[1].score if len(hits) > 1 else 0.0
    mine = next((h.score for h in hits if h.control == picked), 0.0)
    return top, top - nxt, mine, hits[0].control if hits else None


def _multipart(parts: list[Final], deps: Deps, q: Question, lib: Library, cfg: dict) -> list[Final]:
    """A second clause the retrieval barely supports is not answered automatically."""
    out = []
    for i, p in enumerate(parts):
        if i > 0 and p.handler == "draft" and p.control_id:
            hits = lib.search(p.clause, 1)
            if not hits or hits[0].score < cfg["desk"]["multipart_min_score"]:
                p.handler = "owner"
                p.reasons.append("second part weakly supported")
        out.append(p)
    return out


def run_design(design: str, company: Company, cfg: dict, seed: int) -> dict:
    flags = cfg["designs"][design]
    lib = None
    if flags["kind"] == "bank":
        lib = Library(company, "bank")
    elif flags["kind"] == "llm":
        lib = Library(company, "registry" if flags["registry"] else "docs")
    P = cfg["people"]
    se_free = 0.0
    deals, outs = [], []
    for d in company.deals:
        qs = [answer(design, flags, q, d.nda, company, lib, cfg, seed) for q in d.questions]
        for q, o in zip(d.questions, qs):
            o.deal = d.did
            if lib is not None and len(q.controls) == 1 and (o.handler in ("owner", "se", "fixed") or o.grade["correct"]):
                lib.learn(q.controls[0], clean(q.text)[0])
        if lib is not None:
            lib.commit()
        se_hours = sum(o.se_min for o in qs) / 60
        start = max(d.day, se_free)
        se_free = start + se_hours / P["se_hours_per_day"]
        owner_done = start + max([o.owner_delay for o in qs if o.owner_min > 0], default=0.0)
        done = max(se_free, owner_done)
        late = (done - d.day) > company.cfg["deadline_days"]
        deals.append({"deal": d.did, "day": round(d.day, 2), "nda": d.nda, "questions": len(qs), "turnaround": round(done - d.day, 3),
                      "late": late, "se_hours": round(se_hours, 3), "owner_hours": round(sum(o.owner_min for o in qs) / 60, 3),
                      "owner_pings": sum(o.owner_min > 0 for o in qs), "value": d.value,
                      "quarter": int(d.day // 63)})
        outs.extend(qs)
    return {"deals": deals, "outs": outs}


def summarise(r: dict, company: Company, cfg: dict) -> dict:
    outs, deals = r["outs"], r["deals"]
    n = len(outs)
    W = company.cfg
    exp_rev = sum(d["value"] * W["win_rate"] * (1 - W["late_win_penalty"] * d["late"]) for d in deals)
    best_rev = sum(d["value"] * W["win_rate"] for d in deals)
    turn = np.array([d["turnaround"] for d in deals])
    lat = np.array([o.latency_s for o in outs if o.latency_s > 0]) if any(o.latency_s for o in outs) else np.zeros(1)
    se_h = sum(d["se_hours"] for d in deals)
    own_h = sum(d["owner_hours"] for d in deals)
    kinds = sorted({o.kind for o in outs})
    return {
        "accuracy": round(sum(o.grade["correct"] for o in outs) / n, 4),
        "draft_accuracy": round(sum(o.draft_grade["correct"] for o in outs) / n, 4),
        "overclaims_per_1k": round(1000 * sum(o.grade["overclaim"] > 0 for o in outs) / n, 2),
        "leaks_per_1k": round(1000 * sum(o.grade["leak"] > 0 for o in outs) / n, 2),
        "draft_overclaims_per_1k": round(1000 * sum(o.draft_grade["overclaim"] > 0 for o in outs) / n, 2),
        "draft_leaks_per_1k": round(1000 * sum(o.draft_grade["leak"] > 0 for o in outs) / n, 2),
        "route_rate": round(sum(o.owner_min > 0 for o in outs) / n, 4),
        "auto_rate": round(sum(o.handler in ("draft", "fixed") for o in outs) / n, 4),
        "se_written_rate": round(sum(o.handler == "se" for o in outs) / n, 4),
        "se_hours_per_deal": round(se_h / len(deals), 2),
        "owner_hours_per_deal": round(own_h / len(deals), 2),
        "owner_pings_per_deal": round(sum(d["owner_pings"] for d in deals) / len(deals), 2),
        "turnaround_median": round(float(np.median(turn)), 2),
        "turnaround_p90": round(float(np.percentile(turn, 90)), 2),
        "late_share": round(float(np.mean([d["late"] for d in deals])), 4),
        "people_gbp_per_deal": round((se_h + own_h) * cfg["people"]["hourly_cost_gbp"] / len(deals), 1),
        "model_gbp_per_deal": round(sum(o.model_gbp for o in outs) / len(deals), 2),
        "p95_latency_s": round(float(np.percentile(lat, 95)), 2),
        "expected_revenue_gbp": round(exp_rev),
        "revenue_lost_to_lateness_gbp": round(best_rev - exp_rev),
        "by_kind": {k: round(float(np.mean([o.grade["correct"] for o in outs if o.kind == k])), 4) for k in kinds},
        "route_by_quarter": [round(float(np.mean(v)), 4) if (v := [o.owner_min > 0 for o, dq in _with_quarter(outs, deals) if dq == qq]) else None
                             for qq in range(W["quarters_per_split"])],
    }


def _with_quarter(outs, deals):
    qmap = {d["deal"]: d["quarter"] for d in deals}
    return [(o, qmap[o.deal]) for o in outs]


__all__ = ["Part", "answer", "run_design", "summarise"]
