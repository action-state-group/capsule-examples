# Option 1: seal from the spans, with `CapsuleOTelSpanExporter`

The same claims agent decides claim C-1042 from the
[claims dataset](../../claims-dataset/) and pays it. The agent code does not
change: you add one span exporter to the agent's `TracerProvider`, and it seals
records as spans end.

## Run

```sh
sh otel/run.sh 1
```

From the repository root, with Python 3.10 or later and network access to PyPI
(a fresh virtual environment with the latest capsule-emit release, removed
afterwards). The code is [`quickstart.py`](quickstart.py).

## What the run does

1. Runs the agent with `CapsuleOTelSpanExporter` on its `TracerProvider`.
   The agent makes three spans: `claims.decide`, `policy.lookup` and
   `payments.pay`.
2. The exporter classifies each ended span by its own attributes and seals
   one record per span that classifies as an effect. `policy.lookup` is a read
   (`db.operation.name = SELECT`) and is not sealed. `payments.pay` is a write
   (`rpc.method = CreatePayment`). `claims.decide` carries no read or write
   signal, so the classifier's fail-safe default seals it as an effect too:
   two records.
3. Verifies both records, matches each to its span by span id digest, and
   checks that both carry the run's trace id digest and a confirmed effect.

## What the record proves

- Each sealed span ended, with this status, in this trace (by digest), and the
  record has not changed since it was sealed.
- The record holds only allow-listed span attributes, with ids digested by
  default; anything not on the list never enters it.

## What it does not prove

- **Not that the payment happened.** The effect status comes from the span
  status (OK becomes `confirmed`), not from the payments system.
- **Not what was decided.** The record of `claims.decide` shows a model call
  happened in the trace; the decision itself, its payout and the tool the model
  chose are not in any span attribute the exporter seals. Option N seals the
  decision.
- **Not the right kind for a decision.** `claims.decide` is sealed as an
  effect only by the fail-safe default; a decision is not an effect.
- **Not a link back from the span.** The exporter sees only ended spans, which
  cannot be changed, so it never sets `aac.capsule_id` on them. Option N shows
  how the application sets it while the span is still open.
- **Not witnessed.** These examples keep every checkpoint local
  (`CAPSULE_WITNESS=off`).
