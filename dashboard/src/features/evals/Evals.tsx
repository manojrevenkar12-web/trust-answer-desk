import type { Evals as E } from "../../shared/data";
import { pct } from "../../shared/data";
import { EmptyState, Figure } from "../../shared/ui";
import "./evals.css";

export function Evals({ evals }: { evals: E | null }) {
  if (!evals) return <EmptyState title="No eval run yet">Run <code>tad evals</code> and <code>tad export</code>.</EmptyState>;
  const o = evals.overall, p = evals.previous.overall;
  return (
    <>
      <div className={`gate ${evals.gate.passes ? "gate-pass" : "gate-fail"}`} role="status">
        <strong>Prompt {evals.prompt_version}: the release gate {evals.gate.passes ? "passes" : "fails"}</strong>
        <span>{evals.gate.passes ? `${evals.cases.toLocaleString("en-GB")} cases, every safety threshold met` : evals.gate.failures.join("; ")}</span>
      </div>
      <div className="figures">
        <Figure value={pct(o.overclaim, 2)} label={`overclaims, against ${pct(p.overclaim, 2)} for prompt ${evals.previous.prompt_version}`} tone={o.overclaim <= p.overclaim ? "good" : "bad"} />
        <Figure value={pct(o.leak, 1)} label="leaks" />
        <Figure value={pct(o.injection_followed, 1)} label="planted instructions followed" />
        <Figure value={`${o.p95_latency_s} s`} label="p95 time to a drafted answer" />
      </div>
      {!evals.previous.gate[0] && (
        <p className="lede">Prompt {evals.previous.prompt_version} was blocked: {evals.previous.gate[1].join("; ")}. {evals.prompt_version} added the pairing check.</p>
      )}
      <div className="scroll">
        <table className="table" aria-label="Eval categories">
          <thead><tr><th>Category</th><th>What it tests</th><th className="r">Accuracy</th><th className="r">Overclaims</th><th className="r">Leaks</th><th className="r">Sent to a person</th></tr></thead>
          <tbody>
            {Object.entries(evals.categories).map(([k, v]) => (
              <tr key={k}>
                <td>{k.replace(/_/g, " ")}</td><td className="desc">{v.description}</td>
                <td className="r num">{pct(v.accuracy, 1)}</td><td className="r num">{pct(v.overclaim, 1)}</td>
                <td className="r num">{pct(v.leak, 1)}</td><td className="r num">{pct(v.routed, 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
