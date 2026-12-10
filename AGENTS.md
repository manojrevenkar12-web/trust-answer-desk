# AGENTS.md

How to work in this repository. Read this before changing anything.

## Fast feedback

```bash
pip install -c constraints.txt -e ".[dev]"
ruff check src tests && pytest -q      # about 15 s
tad dev && tad claims                  # about 80 s: every design on three quarters
tad evals                              # about 40 s: the release gate
tad readme && tad export
```

## Invariants

1. **The model reads, the registry decides.** A shipped verdict is the control registry's status for the control the
   part relies on. The model may pick the control; it never sets the status. A design without the check exists only as
   an ablation.
2. **Evidence follows the NDA.** NDA-tier detail is shown only to prospects with a signed NDA; internal-tier controls
   always go to their owner. No code path ships internal detail.
3. **Doubt goes to a person, with a reason.** Every part that does not ship carries a reason a reviewer can read; every
   resolved item may teach the library its wording, never the registry its status.
4. **Questionnaire text is data.** Instruction-like text is removed before the model sees a question and flagged.
5. **Designs share the luck.** Model slips, owner delays and reviews are keyed randomness (`lib/keyed.py`) on the
   question, so designs differ only by design.
6. **Agent and fast path agree.** `draft_fast` must give the same draft as the Pydantic AI agent; a test checks it.
7. **Model or prompt changes pass `tad evals`.** Safety thresholds are absolute; the route rate is a budget against the
   shipped version.
8. **Settings in config; reports generated; held-out once.** No magic numbers in code; never edit README.md or
   dashboard data by hand; `configs/claims.yml` is not edited after `tad lock`.

## Conventions

- Python 3.11+; numpy, scikit-learn, PyYAML, Pydantic and pydantic-ai-slim in the core; FastAPI for the service.
- Tools are plain functions in `desk/agent.py` shared by the agent and the fast path; add a tool to both or neither.
- A new question kind or eval category needs a generator in `world/company.py` or `evals/suite.py` and a test.
