import type { Results } from "../../shared/data";
import { gbp, pct } from "../../shared/data";
import { Bar, Figure } from "../../shared/ui";

export function Designs({ data }: { data: Results }) {
  const D = data.results.designs;
  const d = D.desk!, m = D.manual!;
  const maxOver = Math.max(...Object.values(D).map((x) => x.overclaims_per_1k), 1);
  const maxLeak = Math.max(...Object.values(D).map((x) => x.leaks_per_1k), 1);
  const maxSe = Math.max(...Object.values(D).map((x) => x.se_hours_per_deal));
  return (
    <>
      <div className="figures">
        <Figure value={pct(d.accuracy, 2)} label="of shipped answers match the registry" tone="good" />
        <Figure value={`${m.se_hours_per_deal.toFixed(1)} → ${d.se_hours_per_deal.toFixed(1)} h`} label="solution-engineer time per questionnaire" tone="good" />
        <Figure value={`${d.overclaims_per_1k.toFixed(1)} / ${d.leaks_per_1k.toFixed(1)}`} label="overclaims / leaks per 1,000 questions" />
        <Figure value={gbp(m.revenue_lost_to_lateness_gbp - d.revenue_lost_to_lateness_gbp)} label="expected revenue no longer lost to late answers" />
      </div>
      <div className="scroll">
        <table className="table" aria-label="Designs compared">
          <thead><tr><th>Design</th><th className="r">Accuracy</th><th>Overclaims per 1k</th><th>Leaks per 1k</th><th>SE hours per questionnaire</th><th className="r">Owner questions</th><th className="r">Median days</th></tr></thead>
          <tbody>
            {data.order.filter((k) => D[k]).map((k) => {
              const x = D[k]!;
              return (
                <tr key={k} className={k === "desk" ? "hi" : ""}>
                  <td>{data.names[k]}</td>
                  <td className="r num">{pct(x.accuracy, 2)}</td>
                  <td><span className="num">{x.overclaims_per_1k.toFixed(1)}</span><Bar value={x.overclaims_per_1k} max={maxOver} tone="bad" label={`${x.overclaims_per_1k.toFixed(1)} overclaims per 1,000`} /></td>
                  <td><span className="num">{x.leaks_per_1k.toFixed(1)}</span><Bar value={x.leaks_per_1k} max={maxLeak} tone="bad" label={`${x.leaks_per_1k.toFixed(1)} leaks per 1,000`} /></td>
                  <td><span className="num">{x.se_hours_per_deal.toFixed(2)}</span><Bar value={x.se_hours_per_deal} max={maxSe} tone={k === "desk" ? "hi" : undefined} label={`${x.se_hours_per_deal.toFixed(2)} hours`} /></td>
                  <td className="r num">{x.owner_pings_per_deal.toFixed(1)}</td>
                  <td className="r num">{x.turnaround_median.toFixed(1)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
