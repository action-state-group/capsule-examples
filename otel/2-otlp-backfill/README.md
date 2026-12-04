# Option 2: seal an OTLP export after the fact, with `seal_otlp_file`

The same claims agent decides claim C-1042 from the
[claims dataset](../../claims-dataset/) and pays it, with no capsule code at
all. Its spans land in an OTLP/JSON Lines file, the format an OpenTelemetry
Collector's `file` exporter writes. Later, `seal_otlp_file` reads the file and
seals what it holds.

## Run

```sh
sh otel/run.sh 2
```

From the repository root, with Python 3.10 or later and network access to PyPI
(a fresh virtual environment with the latest capsule-emit release, removed
afterwards). The code is [`quickstart.py`](quickstart.py).

The example writes the file itself (see [`otlp_file.py`](../otlp_file.py)), one
export request per line, so it runs without a Collector. To seal your own
Collector's output instead, configure its `file` exporter with the default
JSON encoding and no compression, and pass that file to `seal_otlp_file`:

```yaml
exporters:
  file:
    path: ./claims-agent-traces.jsonl
```

## What the run does

1. Runs the agent and writes its three spans to `claims-agent-traces.jsonl`.
2. `seal_otlp_file` classifies each span exactly as option 1's exporter does
   and seals the two effect spans (`claims.decide` by the fail-safe default,
   `payments.pay`); the read `policy.lookup` is skipped.
3. Verifies both records and checks that each is marked `backfilled` with
   `time_rung: "self_attested"`, that its `import_batch` is the SHA-256 of the
   file's bytes, and that each matches its span by span id digest.
4. Runs `seal_otlp_file` again over the same file: it seals nothing new,
   because the ledger already holds both spans.

## What the record proves

- The span was in this export file when it was sealed, and the record has not
  changed since.
- Which file it came from: `import_batch` is the file's SHA-256, so the records
  of one import can be checked against the file's bytes, the same check option
  3 makes.

## What it does not prove

- **Not when the span ran.** The span's start and end times are the file's own
  claim (`asserted_by: "source"`, `self_attested`). The record proves the span
  existed when it was sealed, not when it says it ran.
- **Not what was decided, and not that the payment happened**, for the reasons
  option 1 gives: the records carry span facts, not the decision, and the
  effect status comes from the span status.
- **Not a live record.** A backfilled record never claims capture time. Do not
  also export the same spans live with option 1: a span the live exporter
  sealed is not recognised as a duplicate.
- **Not witnessed.** These examples keep every checkpoint local
  (`CAPSULE_WITNESS=off`).
