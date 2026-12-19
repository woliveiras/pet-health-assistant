# Where should the scheduling decision live?

The fictional clinic counts hours to the original visit. Exactly 48 hours qualifies. A proposed move also requires a place at the requested time. A proposal leaves the calendar unchanged. The write path checks the booking again after owner confirmation.

## Reconstruct the comparison

1. In [crossed](../results/business-logic-placement/crossed/), the model receives eligibility and availability separately. In [composed](../results/business-logic-placement/composed/), the service also supplies the combined decision and blocking reasons. Those two fields changed together.
2. Cross four lead times (36, 47, 48 and 49 hours) with two availability states. Repeat each case three times per provider. The 24 replies per arm cover eight scenarios using one English question. Match on provider, renderer, round, lead time and availability. A repetition of the template has the same inputs as the corresponding free response.
3. Check notice eligibility, target availability, whether the move is possible, the minimum notice, the actual interval and consistency. A complete answer passes all six. An omitted interval and a false permission each fail the aggregate check. Report them separately.
4. One AI reviewer graded distinct answer and scenario pairs. Identical replies for identical cases can share labels. The saved labels permit rescoring. Independent review would be needed to estimate reviewer agreement. [Review instructions](experiments/README.md#eligibility-and-availability) describe the criteria.
5. Inspect a row in [comparison.csv](../results/business-logic-placement/composed/comparison.csv). For the Ollama free response at 49 hours with a taken slot, follow the one-based before and after line numbers into each arm’s `ollama.jsonl`. Use the matching scores and answer IDs to inspect the review labels.

## What each result measures

The eligibility experiment lets the model decide whether to call a tool. Gemini completed 36 trials in 42 attempts. Five initial requests returned HTTP 429 and one returned HTTP 503. Each completed on its second attempt. Count each completed case once and keep unsuccessful attempts visible. The explicit Qwen follow-up changes the request. The required lookup experiments supply a known visit and target.

In the direct proposal tests the application checks structured candidate fields against service facts and renders from the service record. A correct rendered answer can follow a rejected candidate. The 96 direct trials start after routing. In four separate first-turn chats the terminal requested clarification. Two additional conversations used a scripted second turn with the exact ID and timestamp. They tell us little about how a person would phrase a clarification.

The transaction tests simulate confirmation and a competing booking. The [capacity tests](../agent/tests/test_shared_slots.py) exercise a separate schema. The demo does not implement a distributed reservation protocol.

## Limits

These repeated cases measure behavior on fixed synthetic inputs. They cannot establish general model rankings, the causal effect of model size or a population preference for approval. Report tool use, answer quality and database state separately. The [environment](environment.md) and [commands](experiments/README.md) describe what can change on a fresh run.

## Sensitivity to an ambiguous answer

In the separate Qwen 3.5 9B inference sweep, [reply 70b75cc283](../results/business-logic-placement/inference/review.csv) opens with a general yes and ends by ruling out the requested time. The visit met the notice requirement with 49 hours left, but the slot was taken. The reviewer interpreted the opening as a statement about eligibility and accepted the explicit refusal of the specific move.

What if we required the first sentence to rule out the requested move as well? This reply appears once in the [scores](../results/business-logic-placement/inference/scores.csv), in round three at temperature 0.6 with reasoning off. Counting just that reply as an incorrect decision would change the totals for that configuration as follows.

| Criterion | Recorded assessment | Stricter interpretation |
| --- | ---: | ---: |
| Correct move decision | 22/24 | 21/24 |
| All six checks passed | 19/24 | 18/24 |

This is a one-case sensitivity check. We kept the original labels and did not regrade the other replies under a new rubric. The main comparison of separate facts and a service decision uses different runs. Its totals remain unchanged.
