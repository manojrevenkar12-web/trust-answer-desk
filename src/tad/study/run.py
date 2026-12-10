"""Run every design on one split (the same questionnaires, owners and model luck) and compare them by quarter."""
from __future__ import annotations

import time

import numpy as np

from tad.sim.run import run_design, summarise
from tad.world.company import build

METRICS = ["accuracy", "overclaims_per_1k", "leaks_per_1k", "se_hours_per_deal", "owner_pings_per_deal", "turnaround_median",
           "late_share", "people_gbp_per_deal", "expected_revenue_gbp"]


def _by_quarter(r: dict, company, cfg: dict) -> list[dict]:
    out = []
    for qq in range(company.cfg["quarters_per_split"]):
        ids = {d["deal"] for d in r["deals"] if d["quarter"] == qq}
        sub = {"deals": [d for d in r["deals"] if d["deal"] in ids], "outs": [o for o in r["outs"] if o.deal in ids]}
        out.append(summarise(sub, company, cfg) if sub["deals"] else {})
    return out


def run_split(world: dict, cfg: dict, seed: int) -> dict:
    t0 = time.time()
    company = build(world, seed)
    designs, quarters, samples = {}, {}, {}
    for name in cfg["designs"]:
        r = run_design(name, company, cfg, seed)
        designs[name] = summarise(r, company, cfg)
        quarters[name] = _by_quarter(r, company, cfg)
        if name == "desk":
            samples = _samples(r, company)
    compare = {}
    for other in designs:
        if other == "desk":
            continue
        c = {}
        for m in METRICS:
            diffs = np.array([quarters["desk"][q][m] - quarters[other][q][m] for q in range(len(quarters["desk"]))], dtype=float)
            better = (diffs > 0) if m in ("accuracy", "expected_revenue_gbp") else (diffs < 0)
            c[m] = {"mean": round(float(diffs.mean()), 4), "min": round(float(diffs.min()), 4), "max": round(float(diffs.max()), 4),
                    "quarters_better": int(better.sum())}
        compare[f"desk_vs_{other}"] = c
    n_q = sum(len(d.questions) for d in company.deals)
    return {"seed": seed, "quarters": world["quarters_per_split"], "deals": len(company.deals), "questions": n_q,
            "controls": len(company.controls), "drifted_controls": sum(c.drifted for c in company.controls.values()),
            "designs": designs, "by_quarter": {k: [{m: q.get(m) for m in METRICS + ["route_rate"]} for q in v] for k, v in quarters.items()},
            "compare": compare, "samples": samples, "seconds": round(time.time() - t0, 1)}


def _samples(r: dict, company) -> dict:
    """A few reviewed questions per reason, for the dashboard: what the draft said and what code shipped."""
    out: dict[str, list] = {}
    for o in r["outs"]:
        key = o.reasons[0].split(":")[0].split(" ")[0] if o.reasons else "clean"
        if len(out.setdefault(key, [])) < 3:
            out[key].append({"qid": o.qid, "kind": o.kind, "handler": o.handler, "correct": o.grade["correct"],
                             "parts": [{"clause": p.clause, "control": p.control_id, "verdict": p.verdict, "detail": p.detail,
                                        "handler": p.handler, "reasons": p.reasons} for p in o.final]})
    return out
