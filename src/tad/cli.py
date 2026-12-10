"""
tad dev        run the dev quarters, write results/dev.json
tad claims     evaluate configs/claims.yml on results/dev.json (exit 1 if any fails)
tad heldout    run the held-out quarters once: needs results/heldout.lock to match the committed claims
tad lock       write results/heldout.lock for the claims as committed (refuses if held-out results exist)
tad evals      run the eval suite on the dev cases and check the release gate (exit 1 if the gate fails)
tad readme     regenerate README.md and docs/charts from results/
tad export     write dashboard/public/data/results.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "results"


def _cfg():
    return yaml.safe_load((ROOT / "configs/world.yml").read_text()), yaml.safe_load((ROOT / "configs/platform.yml").read_text())


def _claims():
    return yaml.safe_load((ROOT / "configs/claims.yml").read_text())["claims"]


def _write(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")


def cmd_dev(_a) -> int:
    from tad.study.run import run_split

    w, c = _cfg()
    r = run_split(w, c, w["seeds"]["dev"])
    _write(RES / "dev.json", r)
    print(f"dev: {r['quarters']} simulated quarters, {r['deals']} deals, {r['questions']:,} questions, {r['seconds']} s")
    return 0


def _report(split: str) -> int:
    from tad.study.claims import evaluate

    r = json.loads((RES / f"{split}.json").read_text())
    ev = evaluate(r, _claims())
    _write(RES / f"claims-{split}.json", {"split": split, "held": sum(e["holds"] for e in ev), "total": len(ev), "claims": ev})
    for e in ev:
        print(("HOLDS " if e["holds"] else "FAILS ") + e["id"])
    print(f"{sum(e['holds'] for e in ev)}/{len(ev)} claims hold on {split}")
    return 0 if all(e["holds"] for e in ev) else 1


def cmd_claims(_a) -> int:
    return _report("dev")


def _claims_hash() -> str:
    return hashlib.sha256((ROOT / "configs/claims.yml").read_bytes()).hexdigest()[:16]


def cmd_lock(_a) -> int:
    if (RES / "heldout.json").exists():
        print("held-out results exist; the lock cannot be rewritten")
        return 1
    commit = subprocess.run(["git", "log", "-1", "--format=%h", "--", "configs/claims.yml"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if not commit:
        print("commit configs/claims.yml first")
        return 1
    _write(RES / "heldout.lock", {"claims_sha": _claims_hash(), "claims_commit": commit})
    print(f"locked claims {_claims_hash()} at {commit}")
    return 0


def cmd_heldout(_a) -> int:
    from tad.study.run import run_split

    lock = RES / "heldout.lock"
    if not lock.exists() or json.loads(lock.read_text())["claims_sha"] != _claims_hash():
        print("claims are not locked, or changed since the lock: refusing to run the held-out quarters")
        return 1
    if (RES / "heldout.json").exists():
        print("the held-out quarters has already been run once")
        return 1
    w, c = _cfg()
    r = run_split(w, c, w["seeds"]["heldout"])
    _write(RES / "heldout.json", r)
    _report("heldout")
    return 0


def cmd_evals(_a) -> int:
    import copy

    from tad.evals.suite import gate, run_suite

    w, c = _cfg()
    r = run_suite(w, c, w["seeds"]["dev"])
    prev = copy.deepcopy(c)
    prev["model"].update(verify=False, prompt_version="v2")
    r2 = run_suite(w, prev, w["seeds"]["dev"])
    r["previous"] = {"prompt_version": "v2", "overall": r2["overall"], "gate": list(gate(r2, c["release_gate"]))}
    ok, failures = gate(r, c["release_gate"], baseline=r2["overall"])
    r["gate"] = {"passes": ok, "failures": failures}
    _write(RES / "evals-dev.json", r)
    for f in failures:
        print("GATE FAILS " + f)
    print(f"eval suite: {r['cases']} cases in {len(r['categories'])} categories; release gate {'passes' if ok else 'fails'}")
    return 0 if ok else 1


def cmd_readme(_a) -> int:
    from tad.report.readme import render

    render(ROOT)
    print("README.md and docs/charts regenerated")
    return 0


def cmd_export(_a) -> int:
    from tad.report.export import export

    export(ROOT)
    print("dashboard/public/data/results.json written")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="tad", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("dev", "claims", "heldout", "lock", "evals", "readme", "export"):
        sub.add_parser(name)
    a = p.parse_args(argv)
    return {"dev": cmd_dev, "claims": cmd_claims, "heldout": cmd_heldout, "lock": cmd_lock, "evals": cmd_evals, "readme": cmd_readme,
            "export": cmd_export}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
