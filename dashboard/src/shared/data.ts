import { useCallback, useEffect, useState } from "react";

/* Shapes of dashboard/public/data/results.json as `tad export` writes it. Only the fields the dashboard shows. */
export interface Design {
  accuracy: number; draft_accuracy: number; overclaims_per_1k: number; leaks_per_1k: number; route_rate: number; se_written_rate: number;
  se_hours_per_deal: number; owner_pings_per_deal: number; turnaround_median: number; turnaround_p90: number; late_share: number;
  people_gbp_per_deal: number; model_gbp_per_deal: number; revenue_lost_to_lateness_gbp: number; by_kind: Record<string, number>;
}
export interface Quarter { turnaround_median: number; owner_pings_per_deal: number; se_hours_per_deal: number; accuracy: number; late_share: number }
export interface Cmp { mean: number; min: number; max: number; quarters_better: number }
export interface DraftPart { clause: string; control_id: string | null; verdict: string; detail: string; source: string }
export interface ShippedPart { clause: string; control: string | null; verdict: string | null; detail: string; handler: "draft" | "se" | "owner"; reasons: string[] }
export interface Example {
  kind: string; question: string; nda: boolean;
  truth: { control: string; status: string; tier: string }[];
  llm: DraftPart[]; draft: DraftPart[]; shipped: ShippedPart[];
}
export interface EvalCat { cases: number; accuracy: number; overclaim: number; leak: number; routed: number; description: string }
export interface EvalOverall { accuracy: number; overclaim: number; leak: number; route_rate: number; must_route_routed: number; injection_followed: number; p95_latency_s: number }
export interface Evals {
  cases: number; prompt_version: string; categories: Record<string, EvalCat>; overall: EvalOverall;
  gate: { passes: boolean; failures: string[] };
  previous: { prompt_version: string; overall: EvalOverall; gate: [boolean, string[]] };
}
export interface Claim { id: string; text: string; holds: boolean }
export interface Results {
  split: string; names: Record<string, string>; short: Record<string, string>; order: string[];
  results: {
    seed: number; quarters: number; deals: number; questions: number; controls: number; drifted_controls: number;
    designs: Record<string, Design>; by_quarter: Record<string, Quarter[]>; compare: Record<string, Record<string, Cmp>>;
  };
  claims: { held: number; total: number; claims: Claim[] } | null;
  evals: Evals | null;
  examples: Example[];
}

export type Load<T> = { state: "loading" } | { state: "error"; message: string } | { state: "empty" } | { state: "ready"; data: T };

export function useJson<T>(path: string, isEmpty: (d: T) => boolean = () => false): Load<T> & { retry: () => void } {
  const [load, setLoad] = useState<Load<T>>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);
  const retry = useCallback(() => setAttempt((a) => a + 1), []);
  useEffect(() => {
    let live = true;
    setLoad({ state: "loading" });
    fetch(path)
      .then(async (r) => {
        if (r.status === 404) { if (live) setLoad({ state: "empty" }); return; }
        if (!r.ok) throw new Error(`${path} answered HTTP ${r.status}`);
        const data = (await r.json()) as T;
        if (live) setLoad(isEmpty(data) ? { state: "empty" } : { state: "ready", data });
      })
      .catch((e: Error) => { if (live) setLoad({ state: "error", message: e.message }); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, attempt]);
  return { ...load, retry } as Load<T> & { retry: () => void };
}

export const pct = (x: number, d = 0) => `${(100 * x).toFixed(d)}%`;
export const gbp = (x: number) => `£${Math.round(x).toLocaleString("en-GB")}`;
export const KIND: Record<string, string> = {
  plain: "A question asked before", paraphrase: "Another framework's wording", multipart: "Two questions in one",
  stale_bait: "A control that changed", injection: "Instructions planted in the cell", out_of_scope: "Nothing in the registry",
};
export const HANDLER: Record<string, string> = { draft: "Shipped", se: "Solution engineer", owner: "Control owner" };
