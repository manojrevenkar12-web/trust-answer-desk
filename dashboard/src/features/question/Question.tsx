import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useState } from "react";
import type { DraftPart, Example, ShippedPart } from "../../shared/data";
import { HANDLER, KIND } from "../../shared/data";
import { EmptyState } from "../../shared/ui";
import "./question.css";

const RANK: Record<string, number> = { no: 0, partial: 1, yes: 2 };

function Verdict({ v, tone }: { v: string | null; tone: string }) {
  return <span className={`verdict verdict-${tone}`}>{v ?? "–"}</span>;
}

function judge(p: DraftPart, e: Example, i: number): string {
  const t = e.truth[i];
  if (!t) return p.verdict === "yes" || p.verdict === "partial" ? "bad" : "neutral";
  if (p.control_id !== t.control) return "bad";
  return (RANK[p.verdict] ?? -1) > (RANK[t.status] ?? 0) ? "bad" : p.verdict === t.status ? "ok" : "bad";
}

function DraftLane({ title, note, parts, e }: { title: string; note: string; parts: DraftPart[]; e: Example }) {
  return (
    <section className="lane" aria-label={title}>
      <h3>{title}</h3>
      <p className="lane-note">{note}</p>
      {parts.map((p, i) => (
        <div className={`part part-${judge(p, e, i)}`} key={i}>
          <p className="part-clause">{p.clause}</p>
          <p className="part-line"><Verdict v={p.verdict} tone={judge(p, e, i)} /> {p.control_id ? <code>{p.control_id}</code> : "no control"}</p>
          {p.detail && <p className="part-detail">{p.detail}</p>}
        </div>
      ))}
    </section>
  );
}

function ShippedLane({ parts, reduce }: { parts: ShippedPart[]; reduce: boolean | null }) {
  return (
    <section className="lane lane-shipped" aria-label="What shipped">
      <h3>What shipped</h3>
      <p className="lane-note">After the registry check, the NDA gate and routing</p>
      {parts.map((p, i) => (
        <motion.div className={`part part-${p.handler}`} key={i}
          initial={reduce ? { opacity: 0 } : { opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.25, delay: reduce ? 0 : 0.12 + i * 0.05, ease: [0.2, 0, 0, 1] }}>
          <p className="part-clause">{p.clause}</p>
          <p className="part-line">
            {p.handler === "draft" ? <Verdict v={p.verdict} tone="ok" /> : <span className="verdict verdict-person">{HANDLER[p.handler]}</span>}
            {p.control ? <code>{p.control}</code> : null}
          </p>
          {p.detail && <p className="part-detail">{p.detail}</p>}
          {p.reasons.length > 0 && <ul className="reasons">{p.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
        </motion.div>
      ))}
    </section>
  );
}

export function Question({ examples }: { examples: Example[] }) {
  const [pick, setPick] = useState(0);
  const reduce = useReducedMotion();
  if (examples.length === 0) return <EmptyState title="No example questions">Run <code>tad export</code> to write them.</EmptyState>;
  const e = examples[Math.min(pick, examples.length - 1)]!;
  return (
    <div className="question">
      <div className="picks" role="group" aria-label="Example questions">
        {examples.map((x, i) => (
          <button key={i} className="pick" aria-pressed={i === pick} onClick={() => setPick(i)}>{KIND[x.kind] ?? x.kind}{x.truth[0] ? `: ${x.truth[0].control}` : ""}</button>
        ))}
      </div>
      <AnimatePresence mode="wait">
        <motion.div key={pick} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }}>
          <div className="cell">
            <p className="cell-meta">{e.nda ? "Prospect has signed an NDA" : "No NDA signed yet"}</p>
            <p className="cell-text">{e.question}</p>
            <p className="truth">
              Registry: {e.truth.length === 0 ? "no control covers this" : e.truth.map((t) => (
                <span key={t.control} className="truth-item"><code>{t.control}</code> {t.status}{t.tier !== "public" ? `, ${t.tier}` : ""}</span>
              ))}
            </p>
          </div>
          <div className="lanes">
            <DraftLane title="LLM over policy docs" note="Answers everything, from documents and past answers" parts={e.llm} e={e} />
            <DraftLane title="Agent draft" note="Picks a control per clause and reads the registry" parts={e.draft} e={e} />
            <ShippedLane parts={e.shipped} reduce={reduce} />
          </div>
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
