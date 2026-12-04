# Option N: seal the decision natively, with trace correlation

The claims agent decides claim C-1042 from the [claims dataset](../../claims-dataset/)
(approve, payout 1250.00) and pays it through a payments tool. Your code calls
`seal()` at the moment of the decision, inside the agent's OpenTelemetry span.

## Run

```sh
sh otel/run.sh N
```

From the repository root. It needs Python 3.10 or later and network access to
PyPI: it makes a fresh virtual environment, installs the latest capsule-emit
release, runs [`quickstart.py`](quickstart.py) and removes the environment.

## What the run does

1. **The float refusal and the `Decimal` fix.** The decision is a Pydantic v2
   model. With `payout: float`, `seal()` refuses it and names the field; with
   `payout: Decimal`, the model dumps the payout as the string `"1250.00"`
   and seals.
2. **The decision record.** Inside the open `claims.decide` span it seals the
   decision with an `org.agentactioncapsule.otel` block, built with
   `build_otel_block` from the live span: the trace id, span id and parent
   span id as SHA-256 digests. It then sets the capsule id on the span as
   `aac.capsule_id`, so the span points back to the record.
3. **The payment record.** Inside the open `payments.pay` span it seals the
   payment as a confirmed effect over the tool's response, with its own block.
   The payments tool is a local stub: no money moves.
4. **The action's account.** `seal(who(...), can(...), did(...), audit(...))`
   seals one composition record that cites four members by digest: who acted
   (the agent and operator), under what authority (approve and pay within the
   policy limit), what it did (the decision record), and what checked it (the
   decision matched the dataset's expected decision).
5. **Verification.** Every record verifies; the decision digest matches the
   decision; each record carries the digest of its own span id and of the run's
   trace id; each span carries its record's capsule id; all four composition
   members are in the ledger. Any failed check stops the run with an error.

## What the record proves

- The signer sealed this decision, with this payout, at seal time, and the
  record has not changed since.
- The decision record and the payment record name the same trace, by digest:
  someone holding your trace export can find the spans for each record, and
  each span names its record.
- The composition binds who, can, did and audit members as one account of the
  action; changing any member breaks the reference.

## What it does not prove

- **Not cause.** A shared trace groups the decision and the payment; it does
  not prove the decision caused the payment. A trace id is whatever the
  process that started the trace chose.
- **Not an outside authority.** The `can` member here is the agent's own
  statement of its authority, sealed by the same key. The composition records
  what was claimed; it does not issue or check a grant. A grant someone else
  signed enters with `received()`.
- **Not a telemetry event.** `aac.capsule_id` on a span is a lookup aid with a
  provisional name, not an event of the AAC telemetry-binding profile.
- **Not witnessed.** These examples keep every checkpoint local
  (`CAPSULE_WITNESS=off`). Records are self-attested until you name a witness
  with `CAPSULE_WITNESS_URL`.
- **Not what the model saw.** Only the digest of the sealed decision enters
  the record; no prompt, completion or tool argument text does.

The block is built by hand with `build_otel_block` today. When capsule-emit
can take the trace context from `seal()` directly
([capsule-emit#518](https://github.com/action-state-group/capsule-emit/issues/518)),
this quickstart will use that instead.
