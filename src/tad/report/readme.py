"""Generate README.md and docs/charts/*.svg from results/. Edit docs/README.template.md, never README.md."""
from __future__ import annotations

import json
from pathlib import Path

NAMES = {
    "manual": "Solution engineers answer by hand",
    "answer_bank": "Answer bank: reuse the closest past answer",
    "llm_rag": "LLM over policy docs and past answers",
    "desk": "trust-answer-desk",
    "desk_no_claim_check": "Desk without the registry claim check",
    "desk_no_nda_gate": "Desk without the NDA gate",
    "desk_no_routing": "Desk shipping every draft (no routing)",
}
SHORT = {"manual": "By hand", "answer_bank": "Answer bank", "llm_rag": "LLM + RAG", "desk": "Desk",
         "desk_no_claim_check": "No claim check", "desk_no_nda_gate": "No NDA gate", "desk_no_routing": "No routing"}
ORDER = ["manual", "answer_bank", "llm_rag", "desk", "desk_no_claim_check", "desk_no_nda_gate", "desk_no_routing"]
INK, MUTED, HI, BASE, BAD, RULE = "#14213d", "#5c6370", "#0f7b6c", "#c9ced6", "#b42318", "#e4e7ec"


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _svg(w: int, h: int, body: str, title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{_esc(title)}" '
            f'font-family="Inter, Helvetica, Arial, sans-serif"><rect width="{w}" height="{h}" fill="#ffffff"/>{body}</svg>\n')


def bars(rows: list[tuple[str, float, bool]], title: str, fmt, w=720, x0=230, maxv=None, colour=HI) -> str:
    h = 46 + 30 * len(rows)
    maxv = maxv or max(abs(v) for _, v, _ in rows) * 1.15
    body = f'<text x="16" y="26" font-size="15" font-weight="600" fill="{INK}">{_esc(title)}</text>'
    for k, (label, v, hi) in enumerate(rows):
        y = 44 + 30 * k
        bw = (w - x0 - 90) * max(v, 0) / maxv
        body += f'<text x="{x0 - 10}" y="{y + 15}" font-size="13" text-anchor="end" fill="{INK if hi else MUTED}" font-weight="{600 if hi else 400}">{_esc(label)}</text>'
        body += f'<rect x="{x0}" y="{y + 3}" width="{max(bw, 1):.1f}" height="18" rx="3" fill="{colour if hi else BASE}"/>'
        body += f'<text x="{x0 + bw + 8:.1f}" y="{y + 16}" font-size="13" fill="{INK}">{fmt(v)}</text>'
    return _svg(w, h, body, title)


def lines(series: list[tuple[str, list[tuple[int, float]], bool]], title: str, w=720, h=320, fmt=lambda v: f"€{v:.0f}") -> str:
    x0, y0, x1, y1 = 60, 50, w - 130, h - 50
    allx = [x for _, pts, _ in series for x, _ in pts]
    ally = [y for _, pts, _ in series for _, y in pts]
    xmin, xmax = min(allx), max(allx)
    ymin, ymax = min(0.0, min(ally)), max(ally) * 1.1
    X = lambda v: x0 + (x1 - x0) * (v - xmin) / max(xmax - xmin, 1)
    Y = lambda v: y1 - (y1 - y0) * (v - ymin) / (ymax - ymin)
    body = f'<text x="16" y="26" font-size="15" font-weight="600" fill="{INK}">{_esc(title)}</text>'
    body += f'<line x1="{x0}" y1="{Y(0):.1f}" x2="{x1}" y2="{Y(0):.1f}" stroke="{RULE}"/>'
    for k in range(5):
        v = ymin + (ymax - ymin) * k / 4
        body += f'<text x="{x0 - 8}" y="{Y(v) + 4:.1f}" font-size="11" text-anchor="end" fill="{MUTED}">{fmt(v)}</text>'
    for x in range(xmin, xmax + 1, max(1, (xmax - xmin) // 8)):
        body += f'<text x="{X(x):.1f}" y="{y1 + 18}" font-size="11" text-anchor="middle" fill="{MUTED}">quarter {x}</text>'
    for label, pts, hl in series:
        c = HI if hl else BASE
        d = " ".join(f"{'M' if i == 0 else 'L'}{X(x):.1f},{Y(y):.1f}" for i, (x, y) in enumerate(pts))
        body += f'<path d="{d}" fill="none" stroke="{c}" stroke-width="2.5"/>'
        lx, ly = pts[-1]
        body += f'<text x="{X(lx) + 10:.1f}" y="{Y(ly) + 4:.1f}" font-size="12" fill="{INK if hl else MUTED}">{_esc(label)}</text>'
    return _svg(w, h, body, title)





def _pct(v: float, d: int = 1) -> str:
    return f"{100 * v:.{d}f}%"


def _gbp(v: float) -> str:
    return f"£{v:,.0f}"


def render(root: Path) -> None:
    res = root / "results"
    split = "heldout" if (res / "heldout.json").exists() else "dev"
    r = json.loads((res / f"{split}.json").read_text())
    ev = json.loads((res / "evals-dev.json").read_text()) if (res / "evals-dev.json").exists() else None
    cl = json.loads((res / f"claims-{split}.json").read_text()) if (res / f"claims-{split}.json").exists() else None
    D = r["designs"]
    charts = root / "docs/charts"
    charts.mkdir(parents=True, exist_ok=True)
    rows = lambda m: [(SHORT[k], D[k][m], k == "desk") for k in ORDER]
    (charts / "overclaims.svg").write_text(bars(rows("overclaims_per_1k"), "Answers that claim more than the registry, per 1,000 questions", lambda v: f"{v:.1f}", colour=BAD))
    (charts / "leaks.svg").write_text(bars(rows("leaks_per_1k"), "NDA-only or internal evidence shown to the wrong prospect, per 1,000", lambda v: f"{v:.1f}", colour=BAD))
    (charts / "se_hours.svg").write_text(bars(rows("se_hours_per_deal"), "Solution-engineer hours per questionnaire", lambda v: f"{v:.2f} h"))
    bq = r["by_quarter"]
    series = [(SHORT[k], [(i + 1, q["turnaround_median"]) for i, q in enumerate(bq[k])], k == "desk") for k in ("manual", "answer_bank", "desk")]
    (charts / "turnaround.svg").write_text(lines(series, "Median business days from questionnaire to answers, by quarter", fmt=lambda v: f"{v:.0f} d"))

    def row(k):
        x = D[k]
        return (f"| {NAMES[k]} | {_pct(x['accuracy'], 2)} | {x['overclaims_per_1k']:.1f} | {x['leaks_per_1k']:.1f} | {x['se_hours_per_deal']:.2f} | "
                f"{x['owner_pings_per_deal']:.1f} | {x['turnaround_median']:.1f} | {_pct(x['late_share'], 0)} | {_gbp(x['people_gbp_per_deal'] + x['model_gbp_per_deal'])} |")
    table = "\n".join(row(k) for k in ORDER)
    C = r["compare"]
    cmp_rows = []
    for k in ORDER:
        if k == "desk":
            continue
        c = C[f"desk_vs_{k}"]
        cmp_rows.append(f"| {NAMES[k]} | {100 * c['accuracy']['mean']:+.2f} pts ({c['accuracy']['quarters_better']}/{r['quarters']}) | "
                        f"{c['overclaims_per_1k']['mean']:+.1f} | {c['leaks_per_1k']['mean']:+.1f} | {c['se_hours_per_deal']['mean']:+.2f} h | "
                        f"{c['turnaround_median']['mean']:+.1f} d |")
    kinds = sorted(D["desk"]["by_kind"])
    kind_table = "\n".join(f"| {k.replace('_', ' ')} | " + " | ".join(_pct(D[d]["by_kind"].get(k, 0), 1) for d in ("manual", "answer_bank", "llm_rag", "desk")) + " |"
                           for k in kinds)
    eval_table, gate_line, v2_line = "", "", ""
    if ev:
        eval_table = "\n".join(f"| {k.replace('_', ' ')} | {v['description']} | {_pct(v['accuracy'], 1)} | {_pct(v['overclaim'], 1)} | "
                               f"{_pct(v['leak'], 1)} | {_pct(v['routed'], 0)} |" for k, v in ev["categories"].items())
        o, p = ev["overall"], ev["previous"]["overall"]
        gate_line = (f"Prompt {ev['prompt_version']} on {ev['cases']:,} cases: accuracy {_pct(o['accuracy'], 2)}, overclaims {_pct(o['overclaim'], 2)}, "
                     f"leaks {_pct(o['leak'], 2)}, injections followed {_pct(o['injection_followed'], 1)}, p95 latency {o['p95_latency_s']} s, "
                     f"route rate on answerable questions {_pct(o['route_rate'], 0)}: the gate **{'passes' if ev['gate']['passes'] else 'fails'}**.")
        v2_line = (f"The previous prompt, v2, without the pairing check, shipped overclaims on {_pct(p['overclaim'], 2)} of cases and was "
                   f"{'blocked' if not ev['previous']['gate'][0] else 'passed'} by the same gate"
                   + (f" ({'; '.join(ev['previous']['gate'][1])})." if ev["previous"]["gate"][1] else "."))
    claims_md = "\n".join(f"- {'✅' if c['holds'] else '❌'} **{c['id']}**: {c['text']}" for c in cl["claims"]) if cl else "Not evaluated yet."
    held = f"{cl['held']} of {cl['total']}" if cl else "–"
    m, b, d = D["manual"], D["answer_bank"], D["desk"]
    import yaml

    penalty = yaml.safe_load((root / "configs/world.yml").read_text())["late_win_penalty"]
    W = r
    vals = {
        "split": "held-out" if split == "heldout" else "dev", "seed": r["seed"], "quarters": r["quarters"], "deals": r["deals"],
        "questions": f"{r['questions']:,}", "controls": r["controls"], "drifted": r["drifted_controls"], "seconds": r["seconds"],
        "table": table, "cmp_table": "\n".join(cmp_rows), "kind_table": kind_table, "eval_table": eval_table, "gate_line": gate_line,
        "v2_line": v2_line, "claims": claims_md, "held": held,
        "acc_m": _pct(m["accuracy"], 2), "acc_b": _pct(b["accuracy"], 2), "acc_r": _pct(D["llm_rag"]["accuracy"], 2), "acc_d": _pct(d["accuracy"], 2),
        "err_d": round((1 - d["accuracy"]) * W["questions"]),
        "oc_r": f"{D['llm_rag']['overclaims_per_1k']:.1f}", "oc_d": f"{d['overclaims_per_1k']:.1f}", "oc_ncc": f"{D['desk_no_claim_check']['overclaims_per_1k']:.1f}",
        "lk_b": f"{b['leaks_per_1k']:.1f}", "lk_d": f"{d['leaks_per_1k']:.1f}", "lk_nng": f"{D['desk_no_nda_gate']['leaks_per_1k']:.1f}",
        "lk_r": f"{D['llm_rag']['leaks_per_1k']:.1f}", "lk_m": f"{m['leaks_per_1k']:.1f}",
        "oc_m": f"{m['overclaims_per_1k']:.1f}", "oc_b": f"{b['overclaims_per_1k']:.1f}",
        "se_r": f"{D['llm_rag']['se_hours_per_deal']:.1f}", "ta_r": f"{D['llm_rag']['turnaround_median']:.1f}",
        "penalty": _pct(penalty, 0),
        "se_m": f"{m['se_hours_per_deal']:.1f}", "se_b": f"{b['se_hours_per_deal']:.1f}", "se_d": f"{d['se_hours_per_deal']:.1f}",
        "op_m": f"{m['owner_pings_per_deal']:.1f}", "op_d": f"{d['owner_pings_per_deal']:.1f}",
        "ta_m": f"{m['turnaround_median']:.1f}", "ta_b": f"{b['turnaround_median']:.1f}", "ta_d": f"{d['turnaround_median']:.1f}",
        "ta_nr": f"{D['desk_no_routing']['turnaround_median']:.1f}", "acc_nr": _pct(D["desk_no_routing"]["accuracy"], 2),
        "late_m": _pct(m["late_share"], 0), "late_d": _pct(d["late_share"], 0),
        "lost_m": _gbp(m["revenue_lost_to_lateness_gbp"]), "lost_d": _gbp(d["revenue_lost_to_lateness_gbp"]),
        "cost_m": _gbp(m["people_gbp_per_deal"]), "cost_d": _gbp(d["people_gbp_per_deal"] + d["model_gbp_per_deal"]),
        "model_d": f"£{d['model_gbp_per_deal']:.2f}", "route_d": _pct(d["route_rate"], 1), "se_rate_d": _pct(d["se_written_rate"], 1),
        "draft_d": _pct(d["draft_accuracy"], 1), "p95_d": d["p95_latency_s"],
        "yr_saving": _gbp((m["people_gbp_per_deal"] - d["people_gbp_per_deal"] - d["model_gbp_per_deal"]) * r["deals"] / r["quarters"] * 4),
    }
    tpl = (root / "docs/README.template.md").read_text()
    for k, v in vals.items():
        tpl = tpl.replace("{{" + k + "}}", str(v))
    (root / "README.md").write_text(tpl)
