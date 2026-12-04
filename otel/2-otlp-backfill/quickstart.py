# SPDX-License-Identifier: Apache-2.0
"""Option 2: seal an OTLP export after the fact, with seal_otlp_file.

The same claims agent runs on claim C-1042 with no capsule code at all; its
spans land in an OTLP/JSON Lines file, the form an OpenTelemetry Collector's
``file`` exporter writes. seal_otlp_file then reads the file and seals one
record per span that classifies as an effect. Each record is marked
``backfilled`` and ``self_attested`` and names the file's digest as its
import batch: it never claims the span's time as capture time.

Run: sh otel/run.sh 2
"""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import DEVELOPER, OPERATOR  # noqa: E402
from otlp_file import run_and_export  # noqa: E402

from capsule_emit.ledger import read_ledger  # noqa: E402
from capsule_emit.otel import OTEL_BLOCK_KEY, seal_otlp_file  # noqa: E402
from capsule_emit.verification import verify_capsule  # noqa: E402


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="capsule-2-"))
    ledger = work / "ledger"
    run, export = run_and_export(work)
    print(f"1. agent ran: {run.decision.decision} {run.decision.claim_id} payout {run.decision.payout}; "
          f"spans written to {export.name}")

    report = seal_otlp_file(export, operator=OPERATOR, developer=DEVELOPER, ledger=ledger)
    print(f"2. seal_otlp_file: sealed {len(report.sealed)}, reads skipped {report.skipped_observation}, "
          f"failed {report.failed}, invalid {report.skipped_invalid}")
    # claims.decide (fail-safe default) and payments.pay are effects; policy.lookup is a read.
    assert len(report.sealed) == 2 and report.skipped_observation == 1, report
    assert report.failed == 0 and report.skipped_invalid == 0, report

    batch = hashlib.sha256(export.read_bytes()).hexdigest()
    assert report.import_batch == batch, report

    def sha256(text: str) -> str:
        return hashlib.sha256(text.encode()).hexdigest()

    span_digests = {}
    for line in export.read_text(encoding="utf-8").splitlines():
        for span in json.loads(line)["resourceSpans"][0]["scopeSpans"][0]["spans"]:
            span_digests[sha256(span["spanId"])] = span["name"]
    records = read_ledger(ledger)
    assert sorted(r["capsule_id"] for r in records) == sorted(report.sealed)
    sealed_spans = []
    for record in records:
        block = record["model_attestation"]["compute_attestation"][OTEL_BLOCK_KEY]
        sealed_spans.append(span_digests[block["span_id"]])
        result = verify_capsule(record)
        assert result.ok, [f.detail for f in result.findings]
        mode = record["provenance_mode"]
        assert mode["mode"] == "backfilled", mode
        assert mode["time_rung"] == "self_attested", mode
        assert mode["import_batch"] == batch, mode
        assert mode["imported_at"] != mode["source_asserted_at"], mode
    assert sorted(sealed_spans) == ["claims.decide", "payments.pay"], sealed_spans
    print(f"3. verified: both records VALID, one per effect span (claims.decide, payments.pay), "
          f"marked backfilled and self_attested, "
          f"import batch = SHA-256 of the file ({batch[:16]}...)")

    again = seal_otlp_file(export, operator=OPERATOR, developer=DEVELOPER, ledger=ledger)
    assert again.sealed == () and again.skipped_duplicate == 2, again
    assert len(read_ledger(ledger)) == len(records)
    print("4. a second run over the same file seals nothing new (2 spans already sealed)")
    print(f"ledger: {ledger}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
