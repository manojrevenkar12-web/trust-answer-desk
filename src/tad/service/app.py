"""
The desk as a service: sales engineers upload a questionnaire, get drafted answers with citations and reasons, and
work a review queue of what needs a person. Every resolved item teaches the library the prospect's wording.

TAD_MODEL selects the drafting model: "sim" (default, no API key) or any Pydantic AI model string.
"""
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path

import yaml
from fastapi import FastAPI, HTTPException
from fastapi.responses import Response
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, Field

from tad.desk.agent import Deps, build_agent, run_agent
from tad.desk.checks import finalize
from tad.desk.library import Library
from tad.desk.retrieve import clean
from tad.sim.run import part_scores
from tad.world.company import build

ROOT = Path(os.environ.get("TAD_ROOT", Path(__file__).resolve().parents[3]))
WORLD = yaml.safe_load((ROOT / "configs/world.yml").read_text())
CFG = yaml.safe_load((ROOT / "configs/platform.yml").read_text())
COMPANY = build(WORLD, WORLD["seeds"]["dev"])
LIBRARY = Library(COMPANY, "registry")
MODEL = os.environ.get("TAD_MODEL", CFG["model"]["name"])
AGENT = build_agent(None if MODEL == "sim" else MODEL, registry=True)
FLAGS = CFG["designs"]["desk"]

QUESTIONS = Counter("tad_questions_total", "Questions answered, by who ships the answer", ["handler"])
BLOCKED = Counter("tad_claims_blocked_total", "Drafted claims the registry check changed")
WITHHELD = Counter("tad_evidence_withheld_total", "Evidence withheld from a prospect without an NDA")
LATENCY = Histogram("tad_answer_seconds", "Time to draft and check one question")

QUEUE: dict[str, dict] = {}
SUBMISSIONS: dict[str, dict] = {}

app = FastAPI(title="trust-answer-desk", version="1.0.0")


class QuestionnaireIn(BaseModel):
    prospect: str = Field(min_length=1, max_length=200)
    nda: bool
    questions: list[str] = Field(min_length=1, max_length=1000)


class Resolve(BaseModel):
    control_id: str | None = None
    answer: str = Field(min_length=1, max_length=2000)
    resolved_by: str = Field(min_length=1, max_length=100)


@app.get("/healthz")
def healthz():
    return {"ok": True, "model": MODEL, "controls": len(COMPANY.controls), "library_items": len(LIBRARY.items)}


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


def answer_one(text: str, nda: bool, key: tuple) -> dict:
    t0 = time.perf_counter()
    cleaned, injected = clean(text)
    deps = Deps(LIBRARY, cleaned, True, key, CFG["model"], None, CFG["desk"]["top_k"])
    draft = run_agent(AGENT, deps)
    scores = [part_scores(LIBRARY, p.clause, p.control_id, CFG["desk"]["top_k"]) for p in draft.parts]
    parts = finalize(draft, scores, COMPANY, nda, FLAGS, CFG["desk"], injected, None)
    LATENCY.observe(time.perf_counter() - t0)
    out = []
    for p in parts:
        BLOCKED.inc(any(r.startswith("claim blocked") for r in p.reasons))
        WITHHELD.inc(any(r.startswith("evidence withheld") for r in p.reasons))
        QUESTIONS.labels(p.handler).inc()
        out.append({"clause": p.clause, "control_id": p.control_id, "verdict": p.verdict if p.handler == "draft" else None,
                    "detail": p.detail if p.handler == "draft" else "", "handler": p.handler, "reasons": p.reasons,
                    "citation": f"registry:{p.control_id}" if p.handler == "draft" and p.control_id else None})
    return {"question": text, "parts": out, "status": "drafted" if all(p["handler"] == "draft" for p in out) else "needs_person"}


@app.post("/v1/questionnaires")
def submit(body: QuestionnaireIn):
    sid = "Q-" + hashlib.sha256(f"{body.prospect}|{body.nda}|{'|'.join(body.questions)}".encode()).hexdigest()[:10]
    if sid in SUBMISSIONS:
        return SUBMISSIONS[sid]
    answers = []
    for i, q in enumerate(body.questions):
        a = answer_one(q, body.nda, (sid, i))
        for j, p in enumerate(a["parts"]):
            if p["handler"] != "draft":
                item = f"{sid}-{i}-{j}"
                QUEUE[item] = {"id": item, "submission": sid, "prospect": body.prospect, "question": q, "clause": p["clause"],
                               "route_to": COMPANY.controls[p["control_id"]].owner if p["handler"] == "owner" and p["control_id"] else
                               ("Solution engineer" if p["handler"] == "se" else "Owner"), "reasons": p["reasons"]}
        answers.append(a)
    drafted = sum(a["status"] == "drafted" for a in answers)
    out = {"id": sid, "prospect": body.prospect, "nda": body.nda, "answers": answers,
           "summary": {"questions": len(answers), "drafted": drafted, "needs_person": len(answers) - drafted}}
    SUBMISSIONS[sid] = out
    return out


@app.get("/v1/review")
def review_queue():
    return {"items": sorted(QUEUE.values(), key=lambda x: x["id"])}


@app.post("/v1/review/{item_id}")
def resolve(item_id: str, body: Resolve):
    item = QUEUE.pop(item_id, None)
    if item is None:
        raise HTTPException(404, "no such review item, or it was already resolved")
    if body.control_id:
        if body.control_id not in COMPANY.controls:
            QUEUE[item_id] = item
            raise HTTPException(422, f"unknown control {body.control_id}")
        LIBRARY.learn(body.control_id, item["clause"])
        LIBRARY.commit()
    return {"id": item_id, "resolved_by": body.resolved_by, "learned": bool(body.control_id)}
