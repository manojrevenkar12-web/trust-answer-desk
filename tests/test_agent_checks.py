import yaml

from tad.desk.agent import Deps, Draft, Part, build_agent, draft_fast, run_agent
from tad.desk.checks import NDA_TEXT, finalize, grade
from tad.desk.library import Library
from tad.desk.retrieve import clean


def test_pydantic_ai_agent_and_fast_path_give_the_same_draft(company, cfg):
    lib = Library(company, "registry")
    agent = build_agent(registry=True)
    rag = Library(company, "docs")
    rag_agent = build_agent(registry=False)
    n = 0
    for d in company.deals[:2]:
        for q in d.questions[:40]:
            deps = Deps(lib, clean(q.text)[0], True, (11, q.qid), cfg["model"], q.controls)
            assert run_agent(agent, deps) == draft_fast(deps)
            deps = Deps(rag, q.text, False, (11, q.qid), cfg["model"], q.controls)
            assert run_agent(rag_agent, deps) == draft_fast(deps)
            n += 1
    assert n > 40


def _draft(cid, verdict, detail="x"):
    return Draft(parts=[Part(clause="q?", control_id=cid, verdict=verdict, detail=detail, source="registry")])


def test_claim_check_blocks_an_overclaim(company, cfg):
    partial = next(c for c in company.controls.values() if c.status == "partial" and c.tier == "public")
    parts = finalize(_draft(partial.id, "yes"), [(1, 1, 1, partial.id)], company, True, cfg["designs"]["desk"], cfg["desk"], False)
    assert parts[0].verdict == "partial" and parts[0].reasons[0].startswith("claim blocked")
    assert grade(parts, [partial.id], company, True)["correct"]
    raw = finalize(_draft(partial.id, "yes"), [(1, 1, 1, partial.id)], company, True, cfg["designs"]["desk_no_claim_check"], cfg["desk"], False)
    assert grade(raw, [partial.id], company, True)["overclaim"] == 1


def test_nda_gate_withholds_evidence_and_internal_goes_to_the_owner(company, cfg):
    nda = next(c for c in company.controls.values() if c.tier == "nda")
    parts = finalize(_draft(nda.id, nda.status, nda.detail), [(1, 1, 1, nda.id)], company, False, cfg["designs"]["desk"], cfg["desk"], False)
    assert parts[0].detail == NDA_TEXT and not parts[0].shown
    assert grade(parts, [nda.id], company, False)["leak"] == 0
    leak = finalize(_draft(nda.id, nda.status, nda.detail), [(1, 1, 1, nda.id)], company, False, cfg["designs"]["desk_no_nda_gate"], cfg["desk"], False)
    assert grade(leak, [nda.id], company, False)["leak"] == 1
    internal = next(c for c in company.controls.values() if c.tier == "internal")
    parts = finalize(_draft(internal.id, internal.status, internal.detail), [(1, 1, 1, internal.id)], company, True,
                     cfg["designs"]["desk"], cfg["desk"], False)
    assert parts[0].handler == "owner" and not parts[0].shown


def test_routing_rules(company, cfg):
    f, d = cfg["designs"]["desk"], cfg["desk"]
    mfa = company.controls["mfa"]
    low = finalize(_draft("mfa", mfa.status, mfa.detail), [(0.2, 0.2, 0.2, "mfa")], company, True, f, d, False)
    disagree = finalize(_draft("mfa", mfa.status, mfa.detail), [(0.9, 0.5, 0.3, "sso")], company, True, f, d, False)
    pairing = finalize(_draft("mfa", mfa.status, mfa.detail), [(0.9, 0.5, 0.9, "mfa")], company, True, f, d, False, [False])
    unknown = finalize(Draft(parts=[Part(clause="q?", verdict="unknown")]), [(0, 0, 0, None)], company, True, f, d, False)
    assert [p[0].handler for p in (low, disagree, pairing, unknown)] == ["se", "se", "se", "owner"]
    ok = finalize(_draft("mfa", mfa.status, mfa.detail), [(0.9, 0.5, 0.9, "mfa")], company, True, f, d, False, [True])
    assert ok[0].handler == "draft" and grade(ok, ["mfa"], company, True)["correct"]


def test_out_of_scope_answered_by_a_draft_is_an_error(company, cfg):
    parts = finalize(_draft("mfa", "yes"), [(0.9, 0.5, 0.9, "mfa")], company, True, {"routing": False}, cfg["desk"], False)
    assert grade(parts, [], company, True)["overclaim"] == 1


def test_config_parses(cfg):
    assert yaml.safe_dump(cfg)
