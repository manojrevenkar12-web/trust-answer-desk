import type { Results } from "../../shared/data";
import { EmptyState } from "../../shared/ui";
import "./claims.css";

export function Claims({ data }: { data: Results }) {
  const c = data.claims;
  if (!c) return <EmptyState title="No claims evaluated">Run <code>tad claims</code> and <code>tad export</code>.</EmptyState>;
  return (
    <>
      <p className="claims-score num">{c.held} of {c.total} held on the {data.split === "heldout" ? "held-out" : "dev"} quarters</p>
      <ul className="claims" aria-label="Pre-registered claims">
        {c.claims.map((x) => (
          <li key={x.id} className={x.holds ? "claim-held" : "claim-failed"}>
            <span className="claim-verdict">{x.holds ? "Held" : "Did not hold"}</span>
            <span>{x.text}</span>
          </li>
        ))}
      </ul>
    </>
  );
}
