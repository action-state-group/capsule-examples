# capsule-examples

Runnable examples for Agent Action Capsules, built with
[capsule-emit](https://github.com/action-state-group/capsule-emit).

| Folder | What it holds |
|---|---|
| [`claims-dataset/`](claims-dataset/) | A shared, fictitious insurance-claims dataset: policies, claims and the decision each claim should get. |
| [`otel/`](otel/) | OpenTelemetry quickstarts, one per way of sealing an agent's work: native `seal()`, the span exporter, OTLP backfill, the export digest, the Collector exporter, and the gateway trace-id join. |

Every example runs with one command from the repository root, for example:

```sh
sh otel/run.sh N
```

Each command makes a fresh Python virtual environment, installs the latest
published capsule-emit release, runs the example and checks what it sealed.
OpenTelemetry options 4 and 5 use parts of capsule-emit that no release has
yet, so they install capsule-emit from its source at the current commit of
`main` instead.

## Checks

CI runs the dataset check and every quickstart on each pull request and on
`main`: OpenTelemetry options N, 1, 2 and 3 twice, against the latest
capsule-emit release and against capsule-emit `main`, and options 4 and 5
against capsule-emit `main` only. Each run resolves `main` to one commit and
uses it for every job. To run the same checks locally (it needs uv, git and
Go):

```sh
sh .github/scripts/check-all.sh
```

## License

Apache-2.0. See [LICENSE](LICENSE). Contributions: see
[CONTRIBUTING.md](CONTRIBUTING.md).
