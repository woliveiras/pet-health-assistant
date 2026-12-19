# Scheduling study results

## Tool choice

| Request | Provider | Attempts | Trials | Eligibility lookups |
| --- | --- | --- | --- | --- |
| eligibility | gemini | 42 | 36 | 35 |
| eligibility | ollama | 36 | 36 | 0 |
| eligibility-explicit | ollama | 36 | 36 | 36 |

## Free responses after a required lookup

Each cell counts correct answers out of 24 replies across eight scenarios. Only 12 visits met the notice requirement and only six moves were possible. The decision columns include both the service decision and its reasons.

| What the answer got right | Qwen facts | Qwen decision | Gemini facts | Gemini decision |
| --- | --- | --- | --- | --- |
| Notice eligibility | 24 | 24 | 24 | 24 |
| Availability | 21 | 24 | 24 | 24 |
| Decision on the requested move | 18 | 24 | 24 | 24 |
| Minimum notice | 24 | 24 | 24 | 24 |
| Hours left | 24 | 18 | 24 | 24 |
| Consistent | 21 | 24 | 24 | 24 |
| All six | 18 | 18 | 24 | 24 |

### Qwen by scenario

Each cell covers three repetitions. A complete answer passes all six checks.

| Hours | Facts · open | Facts · taken | Decision · open | Decision · taken |
| --- | --- | --- | --- | --- |
| 36 | ✓ Complete | ✓ Complete | ✓ Complete | ✓ Complete |
| 47 | ✓ Complete | ✓ Complete | ✓ Complete | ✓ Complete |
| 48 | ✓ Complete | × Wrong decision | − Missing interval | − Missing interval |
| 49 | ✓ Complete | × Wrong decision | ✓ Complete | ✓ Complete |

15 matched pairs passed in both runs.

## Direct proposals

The renderer can use verified service facts even if the application rejects the candidate.

| Mode | Trials | Candidates accepted | Expected answers delivered |
| --- | --- | --- | --- |
| guarded | 48 | 1 | 48 |
| guarded-schema | 48 | 48 | 48 |

## Inference settings

The model received separate facts. Times include the graph and the model call.

| Model | Temperature | Reasoning | Trials | Correct move | All six | Median seconds |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen 3.5 9B | 0.0 | False | 24 | 18 | 18 | 1.05 |
| Qwen 3.5 9B | 0.0 | True | 24 | 24 | 24 | 98.80 |
| Qwen 3.5 9B | 0.6 | False | 24 | 22 | 19 | 1.26 |
| Qwen 3.5 9B | 0.6 | True | 24 | 24 | 24 | 63.14 |
| Qwen 3.8 27B | 0.0 | False | 24 | 24 | 24 | 2.33 |
| Qwen 3.8 27B | 0.0 | True | 24 | 24 | 24 | 15.18 |
| Qwen 3.8 27B | 0.6 | False | 24 | 24 | 23 | 2.09 |
| Qwen 3.8 27B | 0.6 | True | 24 | 24 | 24 | 14.62 |
