"""Write the dashboard's data file from results/, plus worked examples: questions, the draft, and what code shipped."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from tad.desk.agent import Deps, draft_fast, verify_pairs
from tad.desk.checks import finalize
from tad.desk.library import Library
from tad.desk.retrieve import clean
from tad.report.readme import NAMES, ORDER, SHORT
from tad.sim.run import part_scores
from tad.world.company import build

WANT = ["plain", "paraphrase", "multipart", "stale_bait", "injection", "out_of_scope"]


def examples(root: Path, n_per_kind: int = 2) -> list[dict]:
    w = yaml.safe_load((root / "configs/world.yml").read_text())
    cfg = yaml.safe_load((root / "configs/platform.yml").read_text())
    seed = w["seeds"]["dev"]
    company = build(w, seed)
    lib, rag = Library(company, "registry"), Library(company, "docs")
    picked: dict[str, list] = {}
    out = []
    for d in company.deals:
        for q in d.questions:
            if q.kind not in WANT or len(picked.setdefault(q.kind, [])) >= n_per_kind:
                continue
            text, injected = clean(q.text)
            deps = Deps(lib, text, True, (seed, q.qid), cfg["model"], q.controls, cfg["desk"]["top_k"])
            draft = draft_fast(deps)
            scores = [part_scores(lib, p.clause, p.control_id, cfg["desk"]["top_k"]) for p in draft.parts]
            final = finalize(draft, scores, company, d.nda, cfg["designs"]["desk"], cfg["desk"], injected, verify_pairs(deps, draft))
            llm = draft_fast(Deps(rag, q.text, False, (seed, q.qid), cfg["model"], q.controls, cfg["desk"]["top_k"]))
            truth = [{"control": c, "status": company.controls[c].status, "tier": company.controls[c].tier} for c in q.controls]
            out.append({"kind": q.kind, "question": q.text, "nda": d.nda, "truth": truth,
                        "llm": [p.model_dump() for p in llm.parts],
                        "draft": [p.model_dump() for p in draft.parts],
                        "shipped": [{"clause": f.clause, "control": f.control_id, "verdict": f.verdict if f.handler == "draft" else None,
                                     "detail": f.detail if f.handler == "draft" else "", "handler": f.handler, "reasons": f.reasons} for f in final]})
            picked[q.kind].append(q.qid)
        if all(len(picked.get(k, [])) >= n_per_kind for k in WANT):
            break
    out.sort(key=lambda e: WANT.index(e["kind"]))
    return out


def export(root: Path) -> None:
    res = root / "results"
    split = "heldout" if (res / "heldout.json").exists() else "dev"
    r = json.loads((res / f"{split}.json").read_text())
    r.pop("samples", None)
    cl = json.loads((res / f"claims-{split}.json").read_text()) if (res / f"claims-{split}.json").exists() else None
    ev = json.loads((res / "evals-dev.json").read_text()) if (res / "evals-dev.json").exists() else None
    if ev:
        ev.pop("failures", None)
    data = {"split": split, "names": NAMES, "short": SHORT, "order": ORDER, "results": r, "claims": cl, "evals": ev, "examples": examples(root)}
    out = root / "dashboard/public/data/results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
