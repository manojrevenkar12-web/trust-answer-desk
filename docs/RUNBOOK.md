# Runbook

## A prospect reports an answer that does not match reality

Find the question in the submission and its shipped part: the control and the reasons. If the registry is wrong, the
owner corrects the registry; every later answer follows. If the control was wrong, resolve it in the review queue with
the right control so the library learns the wording, and add the case to the eval suite.

## Review queue grows

Check `tad_questions_total` by handler. A rise in `se` means new wording the library has not learned: resolve items
with their control. A rise in `owner` means questions outside the registry: ask GRC whether a control is missing.

## Evidence withheld more than expected

`tad_evidence_withheld_total` rises when prospects without an NDA ask for SOC 2 or pen-test detail. Sales should send
the NDA first; the desk is doing its job.

## Release gate fails

Read the failing categories in `results/evals-dev.json`. Safety failures block the change. A route-rate failure can be
accepted only by changing the budget in a reviewed pull request.
