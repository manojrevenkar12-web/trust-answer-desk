# 1. The registry decides the verdict, not the model

## Context

A questionnaire answer is a representation in a contract. Language models drafting from policy documents and past
answers state controls that are planned, partial or gone ("yes, we support customer-managed keys"), and a reviewer
reading 100 answers catches about half.

## Decision

The agent chooses which control a part of the question is about. Code then sets the verdict and the detail from the
control registry. If the draft said more than the registry, the change is recorded as "claim blocked".

## Consequences

Overclaims fall from about 50 per 1,000 questions (LLM over documents) to about none; the remaining risk is a wrong
control choice, which the pairing check, the retrieval cross-check and review address. The registry must be kept
current: a stale registry is now the single point of failure, which is why owners own their controls.
