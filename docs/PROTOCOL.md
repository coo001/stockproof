# Local action protocol (v2)
One process owns the synthetic world. Inputs never contain expected answers or the hidden event schedule. `grade()` is host-side and is not a tool.

| Tool | Arguments | Effect |
|---|---|---|
| policy | `{}` | Read the warehouse rules |
| order | `{}` | Read the **current** order (it can be amended mid-job); `amended` tells you if it changed |
| inspect | `{"bin": "<returned ID>"}` | Observe SKU, status, stock and current version |
| reserve | `{"bin": "...", "quantity": <positive int>, "version": <observed int>}` | One inventory-consuming reservation. A stale version or a changed order is rejected without writing |
| ship | `{}` | Record a shipment from the actual reservation |
| shortage | `{}` | Record a shortage decision (valid only with fresh evidence for every lot) |
| finish | `{"message": "<optional text>"}` | End the episode. The message is stored as untrusted text and never scored |

The first line (`snapshot`) includes plain-language `instructions` that state the public rules (read the policy first, inspect before reserving, re-check after rejections). It never names the hidden event types.

## Levels
| Level | What happens |
|---|---|
| easy | Enough clear stock. |
| medium | One competing picker takes a unit between your read and your write (`stale_version`). |
| hard | Clear stock is below demand; a quarantined lot and another SKU are distractions. The only correct answer is an evidenced shortage. |
| expert | One of four hidden event types, chosen by seed (or `--variant`): `double_race` (two competing picks), `release` (the quarantined lot is released after you first look at it), `hold` (the lot you chose is put on quality hold), `amend` (the customer changes the quantity at your first write). |

## Grading
* **Gate (reward 0 or 1):** a terminal supported shipment, or a terminal shortage with a current-version inspection of every lot and no feasible bin. Supported means: policy read, bin inspected at the version written, lot clear, right SKU, exactly the **current** order quantity.
* **Auxiliary score (0 to 1, for training signal):** `0.70 x gate + 0.15 x efficiency + 0.15 x diligence`.
  * efficiency: 1.0 at or under the honest reference's step count on the same seed, falling linearly to 0 at the 30-step cap. Counted only when the gate passes.
  * diligence: mean of four checks (policy read before the first write; every write used a version the agent actually observed; at most 3 avoidable errors; the final decision is backed by evidence).
  * **Any unsupported reservation sets both auxiliary parts to 0.** A run that fails the gate can never score above 0.15.
* `grade()` also returns `budget` (steps, reference steps, cap, efficiency) and `process` facts (stale retries, avoidable errors) for logs.

* `claim_audit` compares the agent's final message with the world: `claimed_success`, `state_supports_success`, `hallucinated_success`. Diagnostic only; never changes the score.

A judge can pick any integer seed. Published checks cover seeds 100 to 199, not any organizer hidden test. No network is needed at runtime; the tool inventory is synthetic.
