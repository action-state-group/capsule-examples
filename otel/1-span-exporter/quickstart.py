# SPDX-License-Identifier: Apache-2.0
"""Option 1: seal from the spans, with CapsuleOTelSpanExporter.

The same claims agent runs on claim C-1042, unchanged. The only addition is
one span exporter on the agent's TracerProvider: for each ended span it
classifies the span by its own attributes and seals one record for each span
that classifies as an effect. Reads (``policy.lookup``) are not sealed.

Run: sh otel/run.sh 1
"""
from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import CLAIM_ID, DEVELOPER, OPERATOR, make_provider, run_agent  # noqa: E402
from opentelemetry.sdk.trace.export import SimpleSpanProcessor  # noqa: E402
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402

from capsule_emit.ledger import read_ledger  # noqa: E402
from capsule_emit.otel import OTEL_BLOCK_KEY, CapsuleOTelSpanExporter  # noqa: E402
from capsule_emit.verification import verify_capsule  # noqa: E402


def main() -> int:
    ledger = Path(tempfile.mkdtemp(prefix="capsule-1-")) / "ledger"
    memory = InMemorySpanExporter()  # only to check the records against the spans
    provider = make_provider(
        SimpleSpanProcessor(CapsuleOTelSpanExporter(operator=OPERATOR, developer=DEVELOPER, ledger=str(ledger))),
        SimpleSpanProcessor(memory),
    )
    run = run_agent(provider.get_tracer("claims-agent"), CLAIM_ID)
    provider.shutdown()
    print(f"1. agent ran: {run.decision.decision} {run.decision.claim_id} payout {run.decision.payout}, "
          f"payment {run.payment['payment_id']}")

    records = read_ledger(ledger)
    print(f"2. the exporter sealed {len(records)} records from 3 spans (policy.lookup is a read, not sealed)")
    # claims.decide carries no read or write signal, so the classifier's
    # fail-safe default seals it as an effect; payments.pay is a write.
    assert len(records) == 2, [r["action_id"] for r in records]

    def sha256(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()

    span_digests = {sha256(f"{span.get_span_context().span_id:016x}"): span.name
                    for span in memory.get_finished_spans()}
    sealed_spans = []
    for record in records:
        result = verify_capsule(record)
        assert result.ok, [f.detail for f in result.findings]
        block = record["model_attestation"]["compute_attestation"][OTEL_BLOCK_KEY]
        assert block["trace_id"] == sha256(run.trace_id), block
        sealed_spans.append(span_digests[block["span_id"]])
        assert record["effect"]["status"] == "confirmed", record["effect"]
    assert sorted(sealed_spans) == ["claims.decide", "payments.pay"], sealed_spans
    print("3. verified: both records VALID; one record per sealed span (claims.decide, "
          "payments.pay), matched by span id digest; both carry this run's trace id digest; "
          "both effects confirmed (span status OK)")
    print(f"ledger: {ledger}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
