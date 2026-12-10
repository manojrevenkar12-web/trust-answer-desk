import { useState } from "react";
import type { Results } from "./shared/data";
import { useJson } from "./shared/data";
import { EmptyState, ErrorState, Section, Skeleton } from "./shared/ui";
import { Question } from "./features/question/Question";
import { Designs } from "./features/designs/Designs";
import { Evals } from "./features/evals/Evals";
import { Turnaround } from "./features/turnaround/Turnaround";
import { Claims } from "./features/claims/Claims";
import "./app.css";

const VIEWS = ["One question", "Designs compared", "Evals", "Turnaround", "Claims"] as const;
type View = (typeof VIEWS)[number];

function Body({ view, data }: { view: View; data: Results }) {
  const r = data.results;
  const split = data.split === "heldout" ? "held-out" : "dev";
  if (view === "One question")
    return (
      <Section title="One questionnaire cell, three answers" lede="The same question answered by an LLM over the policy documents, by the agent's draft, and by what code lets ship. Red is a claim the registry does not support.">
        <Question examples={data.examples} />
      </Section>
    );
  if (view === "Designs compared")
    return (
      <Section title="What each design ships" lede={`${r.quarters} ${split} quarters, ${r.deals} questionnaires, ${r.questions.toLocaleString("en-GB")} questions; every design meets the same questions, owners and model luck.`}>
        <Designs data={data} />
      </Section>
    );
  if (view === "Evals")
    return (
      <Section title="The release gate" lede="Every model or prompt change runs 100 cases in each category against a library that has learned nothing yet. Safety thresholds are absolute.">
        <Evals evals={data.evals} />
      </Section>
    );
  if (view === "Turnaround")
    return (
      <Section title="Days to answers, quarter by quarter" lede="By hand, the queue builds as deals arrive; owners set the pace once drafting is fast.">
        <Turnaround data={data} />
      </Section>
    );
  return (
    <Section title="Claims written before the held-out quarters ran" lede="Locked by hash in results/heldout.lock before the held-out run.">
      <Claims data={data} />
    </Section>
  );
}

export function App() {
  const load = useJson<Results>("./data/results.json", (d) => !d.results || Object.keys(d.results.designs ?? {}).length === 0);
  const [view, setView] = useState<View>("One question");
  return (
    <div className="app">
      <header className="masthead">
        <h1>trust-answer-desk</h1>
        <p>Security questionnaires answered from the control registry, not from memory.</p>
        <nav aria-label="Views">
          {VIEWS.map((v) => <button key={v} aria-pressed={v === view} onClick={() => setView(v)}>{v}</button>)}
        </nav>
      </header>
      <main>
        {load.state === "loading" && <Skeleton label="Loading the study results" />}
        {load.state === "error" && <ErrorState message={load.message} onRetry={load.retry} />}
        {load.state === "empty" && <EmptyState title="No results yet">Run <code>tad dev</code> and <code>tad export</code> to write <code>public/data/results.json</code>.</EmptyState>}
        {load.state === "ready" && <Body view={view} data={load.data} />}
      </main>
    </div>
  );
}
