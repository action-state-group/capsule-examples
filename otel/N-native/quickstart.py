# SPDX-License-Identifier: Apache-2.0
"""Option N: seal the decision natively with seal(), correlated to the trace.

The claims agent decides claim C-1042 inside an OpenTelemetry span and pays it
through the payments tool. This quickstart:

1. shows seal() refusing a Pydantic model with a float payout, and the Decimal fix;
2. seals the decision inside the open ``claims.decide`` span, with the
   ``org.agentactioncapsule.otel`` block (trace and span ids as SHA-256
   digests) and the capsule id stamped back on the span;
3. seals the payment the same way inside the open ``payments.pay`` span;
4. composes the action's account: seal(who(...), can(...), did(...), audit(...));
5. verifies every record it sealed.

Run: sh otel/run.sh N
"""
from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import CLAIM_ID, DEVELOPER, OPERATOR, ClaimDecision, FloatClaimDecision, make_provider, run_agent  # noqa: E402
from agent_action_capsule.canonical import FloatInDigestError  # noqa: E402
from opentelemetry.sdk.trace.export import SimpleSpanProcessor  # noqa: E402
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402

from capsule_emit import audit, can, did, seal, who  # noqa: E402
from capsule_emit.ledger import read_ledger  # noqa: E402
from capsule_emit.otel import OTEL_BLOCK_KEY, REVERSE_JOIN_ATTRIBUTE, build_otel_block, stamp_reverse_join  # noqa: E402
from capsule_emit.verification import verify_capsule  # noqa: E402
from capsule_emit.verify import verify_input_digest  # noqa: E402


def otel_block(span: Any, name: str) -> dict[str, Any]:
    """The correlation block for a live span: ids digested (the default)."""
    ctx = span.get_span_context()
    parent = span.parent.span_id if span.parent is not None else None
    return build_otel_block(
        name,
        trace_id=f"{ctx.trace_id:032x}",
        span_id=f"{ctx.span_id:016x}",
        parent_span_id=f"{parent:016x}" if parent is not None else None,
    )


def main() -> int:
    ledger = Path(tempfile.mkdtemp(prefix="capsule-n-")) / "ledger"
    common = {"operator": OPERATOR, "developer": DEVELOPER, "ledger": ledger}
    memory = InMemorySpanExporter()
    provider = make_provider(SimpleSpanProcessor(memory))
    tracer = provider.get_tracer("claims-agent")
    sealed: dict[str, Any] = {}

    def on_decide(span: Any, decision: ClaimDecision) -> None:
        # 1. The float refusal, then the Decimal fix.
        as_float = FloatClaimDecision(**{**decision.model_dump(), "payout": float(decision.payout)})
        try:
            seal(as_float, action="decide_claim", **common)
        except FloatInDigestError as exc:
            assert "payout" in str(exc), exc
            print(f"1. float payout refused, as expected:\n   {exc}")
        else:
            raise AssertionError("seal() accepted a float payout")
        # 2. The decision record, correlated to this span.
        capsule = seal(
            decision,
            action="decide_claim",
            extra_compute={OTEL_BLOCK_KEY: otel_block(span, "claims.decide")},
            **common,
        )
        stamp_reverse_join(span, capsule.capsule_id)
        sealed["decision"] = capsule
        print(f"2. Decimal payout sealed: decision {decision.decision} {decision.claim_id} "
              f"payout {decision.payout} -> capsule {capsule.capsule_id[:16]}...")

    def on_pay(span: Any, decision: ClaimDecision, payment: dict[str, str]) -> None:
        # 3. The payment effect, correlated to its own span in the same trace.
        capsule = seal(
            {"claim_id": decision.claim_id, "amount": f"{decision.payout:.2f}", "currency": "USD"},
            action="pay_claim",
            agent_output=payment,
            effect={"type": "pay_claim", "status": "confirmed"},
            extra_compute={OTEL_BLOCK_KEY: otel_block(span, "payments.pay")},
            **common,
        )
        stamp_reverse_join(span, capsule.capsule_id)
        sealed["payment"] = capsule
        print(f"3. payment {payment['payment_id']} {payment['amount']} {payment['currency']} sealed "
              f"-> capsule {capsule.capsule_id[:16]}...")

    run = run_agent(tracer, CLAIM_ID, on_decide=on_decide, on_pay=on_pay)
    provider.shutdown()
    spans = {span.name: span for span in memory.get_finished_spans()}
    decision_capsule, payment_capsule = sealed["decision"], sealed["payment"]

    # 4. The action's account: who acted, under what authority, what it did, who checked.
    expected = run.claim["expected"]
    composition = seal(
        who({"agent": DEVELOPER, "operator": OPERATOR}),
        can({"authority": "approve and pay claims within the policy coverage limit", "policy_id": run.claim["policy_id"]}),
        did(decision_capsule),
        audit({"check": "decision matches the dataset's expected decision",
               "expected": expected["decision"], "payout": expected["payout"],
               "result": "pass" if expected["decision"] == run.decision.decision else "fail"}),
        **common,
    )
    print(f"4. who/can/did/audit composition -> capsule {composition.capsule_id[:16]}...")

    # 5. Verify what was sealed.
    assert run.decision.decision == expected["decision"] and str(run.decision.payout) == expected["payout"]
    for label, capsule in (("decision", decision_capsule), ("payment", payment_capsule), ("composition", composition)):
        result = verify_capsule(capsule.capsule)
        assert result.ok, (label, [f.detail for f in result.findings])
    digest = verify_input_digest(decision_capsule.capsule, run.decision)
    assert digest.ok, digest
    def sha256(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()

    for name, capsule in (("claims.decide", decision_capsule), ("payments.pay", payment_capsule)):
        span = spans[name]
        block = capsule.capsule["model_attestation"]["compute_attestation"][OTEL_BLOCK_KEY]
        assert block["trace_id"] == sha256(run.trace_id), block
        assert block["span_id"] == sha256(f"{span.get_span_context().span_id:016x}"), (name, block)
        assert span.attributes[REVERSE_JOIN_ATTRIBUTE] == capsule.capsule_id, name
    assert REVERSE_JOIN_ATTRIBUTE not in spans["policy.lookup"].attributes
    effect = payment_capsule.capsule["effect"]
    assert (effect["type"], effect["status"]) == ("pay_claim", "confirmed"), effect
    members = composition.capsule["model_attestation"]["compute_attestation"]["composed_members"]
    assert [m["slot"] for m in members] == ["who", "can", "did", "audit"], members
    assert members[2]["digest"] == decision_capsule.capsule_id
    in_ledger = {record["capsule_id"] for record in read_ledger(ledger)}
    assert {m["digest"] for m in members} <= in_ledger, "a composition member is missing from the ledger"
    print("5. verified: all three records VALID; the decision digest matches the decision; "
          "decision and payment each carry the digest of their own span id and of the "
          "same trace id, and each span carries its capsule id; the composition cites all "
          "four members, each in the ledger, with the decision in its did slot")
    print(f"ledger: {ledger}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
