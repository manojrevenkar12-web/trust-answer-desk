# 3. Ship model and prompt changes through an eval gate

## Context

Prompt v2 looked fine on a spot check. On the eval suite it shipped overclaims on new wordings: the model took the
nearest control when nothing fit.

## Decision

`tad evals` runs 11 categories of cases drawn from real questionnaire failure modes against an empty-learning library.
Leaks and followed injections must be zero, overclaims at most 0.3%, internal and out-of-scope questions must all reach
a person; the route rate may rise by at most 5 points over the shipped version. v3 added a pairing check and passed.

## Consequences

Cost metrics can trade off against safety only within a budget, and safety never. The suite must grow when a new
failure appears in production: the review queue is where those cases come from.
