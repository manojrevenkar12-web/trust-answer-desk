import type { Results } from "../../shared/data";
import "./turnaround.css";

const W = 640, H = 260, L = 48, B = 34, T = 14, R = 130;
const SERIES = ["manual", "answer_bank", "desk"] as const;

export function Turnaround({ data }: { data: Results }) {
  const bq = data.results.by_quarter;
  const n = bq.desk?.length ?? 0;
  if (n === 0) return <p className="lede">No quarterly results in this export.</p>;
  const vals = SERIES.flatMap((k) => (bq[k] ?? []).map((q) => q.turnaround_median));
  const y1 = Math.ceil(Math.max(...vals, 1) / 2) * 2;
  const sx = (i: number) => L + (i / Math.max(1, n - 1)) * (W - L - R);
  const sy = (v: number) => T + (1 - v / y1) * (H - T - B);
  const ticks = Array.from({ length: y1 / 2 + 1 }, (_, i) => i * 2);
  return (
    <>
      <div className="plot-wrap">
        <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Median business days to answers by quarter" className="plot">
          {ticks.map((t) => (
            <g key={t}><line x1={L} x2={W - R} y1={sy(t)} y2={sy(t)} className="plot-grid" /><text x={L - 8} y={sy(t) + 4} textAnchor="end" className="plot-tick">{t} d</text></g>
          ))}
          {Array.from({ length: n }, (_, i) => <text key={i} x={sx(i)} y={H - 10} textAnchor="middle" className="plot-tick">quarter {i + 1}</text>)}
          {SERIES.map((k) => {
            const pts = bq[k] ?? [];
            const d = pts.map((q, i) => `${i ? "L" : "M"}${sx(i)},${sy(q.turnaround_median)}`).join("");
            const last = pts[pts.length - 1];
            return (
              <g key={k}>
                <path d={d} className={`line line-${k}`} />
                {last && <text x={sx(pts.length - 1) + 8} y={sy(last.turnaround_median) + 4} className={`plot-label label-${k}`}>{data.short[k]}</text>}
              </g>
            );
          })}
        </svg>
      </div>
      <div className="scroll" style={{ marginTop: "var(--space-5)" }}>
        <table className="table" aria-label="Quarters">
          <thead><tr><th>Quarter</th>{SERIES.map((k) => <th key={k} className="r">{data.short[k]}: days / late / owner questions</th>)}</tr></thead>
          <tbody>
            {Array.from({ length: n }, (_, i) => (
              <tr key={i}>
                <td className="num">{i + 1}</td>
                {SERIES.map((k) => {
                  const q = bq[k]?.[i];
                  return <td key={k} className="r num">{q ? `${q.turnaround_median.toFixed(1)} / ${Math.round(100 * q.late_share)}% / ${q.owner_pings_per_deal.toFixed(1)}` : "–"}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
