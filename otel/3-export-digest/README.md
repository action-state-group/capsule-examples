# Option 3: seal the trace export file's digest

The same claims agent decides claim C-1042 from the
[claims dataset](../../claims-dataset/) and pays it, with no capsule code. Its
spans land in an OTLP/JSON Lines export file, as in option 2. One `seal()`
records the file's name and SHA-256.

## Run

```sh
sh otel/run.sh 3
```

From the repository root, with Python 3.10 or later and network access to PyPI
(a fresh virtual environment with the latest capsule-emit release, removed
afterwards). The code is [`quickstart.py`](quickstart.py).

## What the run does

1. Runs the agent and writes its spans to `claims-agent-traces.jsonl`.
2. Seals `{"export": "claims-agent-traces.jsonl", "sha256": "<hex>"}`.
3. Checks the file later, from what is on disk: reads the record back from the
   ledger, verifies it, recomputes the file's SHA-256 and checks it against the
   sealed digest (`verified`).
4. Changes one byte in a copy of the file: the same check fails
   (`digest_mismatch`).

## What the record proves

- The file has not changed since it was sealed: anyone holding the file and
  the record can recompute the SHA-256 and compare.
- It covers every span in the file, including the reads the other options
  skip.

## What it does not prove

- **Nothing about what is in the file.** The record holds one digest. It says
  nothing about which spans, decisions or effects the file holds, or whether
  they are true.
- **Not when the spans ran**, only that the file existed when it was sealed.
- **Not that the file is complete.** Spans that never reached the export, for
  example unsampled ones, are not covered.
- **Not witnessed.** These examples keep every checkpoint local
  (`CAPSULE_WITNESS=off`).
