# 2. Send doubts about matching to engineers and gaps to owners

## Context

Routing every unsure answer to the control owner made the desk accurate but slow: owners answer in half a day to four
days, and they were asked more often than when engineers answered by hand.

## Decision

Two queues. Questions nothing in the registry covers and internal information go to the owner. Doubts about which
control a question means (low retrieval confidence, two close candidates, model and retrieval disagreeing, a failed
pairing check) go to a solution engineer, who can pick the control in a minute. Every resolution can teach the library
the wording.

## Consequences

Owners are interrupted less than today; turnaround is bounded by the owner questions that remain. Shipping every draft
would be faster and is measured as an ablation; it costs about 4 points of accuracy.
