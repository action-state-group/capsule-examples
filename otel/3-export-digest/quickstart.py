# SPDX-License-Identifier: Apache-2.0
"""Option 3: seal the trace export file's digest.

The same claims agent runs on claim C-1042 with no capsule code; its spans land
in an OTLP/JSON Lines export file. One seal() records the file's name and
SHA-256. To check the file later, recompute its SHA-256 and test it against
the sealed digest: a match means the file is unchanged since it was sealed.

Run: sh otel/run.sh 3
"""
from __future__ import annotations

import hashlib
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import DEVELOPER, OPERATOR  # noqa: E402
from otlp_file import run_and_export  # noqa: E402

from capsule_emit import seal  # noqa: E402
from capsule_emit.ledger import read_ledger  # noqa: E402
from capsule_emit.verification import verify_capsule  # noqa: E402
from capsule_emit.verify import VerifyReason, verify_input_digest  # noqa: E402


def export_statement(path: Path) -> dict[str, str]:
    """What is sealed: the export's file name and the SHA-256 of its bytes."""
    return {"export": path.name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="capsule-3-"))
    run, export = run_and_export(work)
    print(f"1. agent ran: {run.decision.decision} {run.decision.claim_id} payout {run.decision.payout}; "
          f"spans written to {export.name}")

    statement = export_statement(export)
    ledger = work / "ledger"
    capsule = seal(statement, action="seal_trace_export", operator=OPERATOR, developer=DEVELOPER, ledger=ledger)
    print(f"2. sealed {export.name} sha256 {statement['sha256'][:16]}... -> capsule {capsule.capsule_id[:16]}...")

    # Check later, from what is on disk: the record as the ledger holds it, and the file.
    record = next(r for r in read_ledger(ledger) if r["capsule_id"] == capsule.capsule_id)
    result = verify_capsule(record)
    assert result.ok, [f.detail for f in result.findings]
    check = verify_input_digest(record, export_statement(export))
    assert check.reason is VerifyReason.VERIFIED, check
    print(f"3. verified: record VALID; the file's recomputed SHA-256 matches the sealed one ({check.reason.value})")

    copy = work / "tampered.jsonl"
    data = bytearray(export.read_bytes())
    data[len(data) // 2] ^= 0x01
    copy.write_bytes(bytes(data))
    tampered = verify_input_digest(record, {"export": export.name, "sha256": export_statement(copy)["sha256"]})
    assert tampered.reason is VerifyReason.DIGEST_MISMATCH, tampered
    print(f"4. a copy with one byte changed fails the check ({tampered.reason.value})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
