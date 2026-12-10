# Held-out log

The held-out quarters (seed 9133: three quarters, 96 questionnaires, 9,556 questions; 8 of 48 controls changed since
the answer bank was written) were run once, on 10 December 2026, after the claims in `configs/claims.yml` were
committed and locked by hash in `results/heldout.lock` (claims `f2b51606e5bb46c2`, commit `42806bd`). Nothing in code
or configs changed between the lock and the run.

## Result: 10 of 10 claims held

| | Dev | Held-out |
|---|---|---|
| Accuracy: by hand / answer bank / LLM + RAG / desk | 98.52% / 96.82% / 86.30% / 99.97% | 98.72% / 95.97% / 85.01% / 99.97% |
| Overclaims per 1,000: LLM + RAG / desk / desk without claim check | 49.8 / 0.0 / 21.9 | 47.3 / 0.0 / 20.1 |
| Leaks per 1,000: answer bank / desk / desk without NDA gate | 30.6 / 0.0 / 26.5 | 39.6 / 0.0 / 35.1 |
| Solution-engineer hours per questionnaire: by hand / bank / desk | 7.0 / 2.8 / 1.7 | 7.3 / 2.9 / 1.7 |
| Owner questions per questionnaire: by hand / desk | 8.4 / 4.8 | 10.1 / 6.5 |
| Median days to answers: by hand / bank / desk / desk shipping every draft | 6.3 / 3.4 / 3.2 / 0.4 | 8.0 / 3.4 / 3.2 / 0.4 |
| Questionnaires late: by hand / desk | 16% / 0% | 35% / 0% |
| Expected revenue lost to late answers: by hand / desk | £67,408 / £0 | £181,796 / £0 |
| People and model cost per questionnaire: by hand / desk | £739 / £224 | £793 / £254 |

## What the results rest on

The accuracy, overclaim and leak figures follow from the registry and the code, given the model's configured error
rates and a reviewer who catches 55% of wrong drafts. The turnaround and lateness figures depend on the assumed
engineer capacity (4.2 hours a day) and owner delays: the held-out quarters brought more questions, the hand-answered
queue grew and a third of questionnaires missed their deadline, while the desk's turnaround stayed bounded by owners.

Two findings are weaker than the headline. The answer bank already gets most of the turnaround gain; the desk's
advantage over it is safety (no stale or leaked answers) and a third fewer engineer hours. And shipping every draft
would answer in under half a day, but at 95.5% accuracy with 17 overclaims per 1,000: the days the desk spends are
owners answering what the registry does not cover.

## Correction after the run

CI's reproduction job found that the committed `results/dev.json` had been produced before a late change to the
simulated model (made for the service, where no truth is known). The change also stopped the LLM + RAG baseline from
inventing answers to questions nothing in the registry covers. The locked code and the held-out run both include it;
`results/dev.json` has been regenerated with the locked code. Only the LLM + RAG baseline moved (overclaims per 1,000
on dev: 53.5 before, 49.8 now), all 10 claims still hold on dev, and nothing else changed. The baseline is therefore
somewhat kinder than intended on out-of-scope questions; it was left as locked rather than changed after the run.
