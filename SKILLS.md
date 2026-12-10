# SKILLS.md

## Gate a model or prompt change

1. Change `model` in `configs/platform.yml` (or the instructions in `src/tad/desk/agent.py`) and bump `prompt_version`.
2. `tad evals`. It exits 1 if any safety threshold fails or the route rate rises more than the budget over the shipped
   version; `results/evals-dev.json` lists the failing cases by category.
3. For a real model, run the service with `TAD_MODEL=<pydantic-ai model string>` and the same suite before switching.

## Add a control to the registry

Add it to `controls` in `configs/world.yml` with status, tier, owner, detail and three phrasings; `pytest -q`. Tier
`internal` means the owner always answers.

## Add an eval category

Add it to `CATEGORIES` and the case generator in `src/tad/evals/suite.py`, with a test that it is graded; if a person
must always answer it, add it to `MUST_ROUTE`.

## Work the review queue

`GET /v1/review` lists items with who should answer and why. Resolve with `POST /v1/review/{id}`; name the control when
the item was about one, so the library learns the wording.

## Run the held-out quarters

Only once: `tad lock`, commit the lock, `tad heldout`, write `docs/HELDOUT_LOG.md`, `tad readme && tad export`, commit.
