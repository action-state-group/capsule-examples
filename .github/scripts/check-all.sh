#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# The repository's full check, the same jobs CI runs:
#   1. the claims dataset check and its self-test;
#   2. the claims agent over every claim and every OpenTelemetry quickstart,
#      on Python 3.10 and 3.13, against the latest capsule-emit release;
#   3. the same against capsule-emit main, resolved once at the start;
#   4. options 4 and 5, which only capsule-emit main has, from its source at
#      that same commit;
#   5. the OpenTelemetry demo, on the release and on main: it starts its own
#      Jaeger container, checks both lookups, and resets.
# Needs uv (https://docs.astral.sh/uv/) to find the two interpreters, git,
# Go for option 4, and Docker for the demo:
#   uv python install 3.10 3.13
set -eu

root=$(cd "$(dirname "$0")/../.." && pwd)
cd "$root"

for version in 3.10 3.13; do
  if ! uv python find --no-project "$version" >/dev/null 2>&1; then
    echo "check-all: Python $version not found; run: uv python install $version" >&2
    exit 1
  fi
done

echo "== dataset"
python3 .github/scripts/check_dataset.py --self-test

resolved=$(sh .github/scripts/resolve-capsule-emit-main.sh)
sha=$(printf '%s\n' "$resolved" | sed -n 's/^sha=//p')
spec=$(printf '%s\n' "$resolved" | sed -n 's/^spec=//p')
if [ -z "$sha" ] || [ -z "$spec" ]; then
  echo "check-all: could not resolve capsule-emit main" >&2
  exit 1
fi
for version in 3.10 3.13; do
  python=$(uv python find --no-project "$version")
  for option in agent N 1 2 3; do
    echo "== $option on the latest capsule-emit release ($python)"
    env -u CAPSULE_EMIT_SPEC PYTHON="$python" sh otel/run.sh "$option"
    echo "== $option on capsule-emit main ($python)"
    CAPSULE_EMIT_SPEC="$spec" PYTHON="$python" sh otel/run.sh "$option"
  done
  for option in 4 5; do
    echo "== $option on capsule-emit main source ($python)"
    env -u CAPSULE_EMIT_SPEC CAPSULE_EMIT_MAIN_SHA="$sha" PYTHON="$python" sh otel/run.sh "$option"
  done
done
# The demo starts its own Jaeger; a DEMO_JAEGER_URL from your shell would skip
# that, and a failed check must not leave the container on its ports.
unset DEMO_JAEGER_URL DEMO_OTLP_ENDPOINT
for source in release main; do
  echo "== otel demo on capsule-emit $source"
  if [ "$source" = main ]; then
    CAPSULE_EMIT_SPEC="$spec"
  else
    unset CAPSULE_EMIT_SPEC
  fi
  export CAPSULE_EMIT_SPEC
  sh otel/demo.sh reset
  status=0
  { sh otel/demo.sh && sh otel/demo.sh check; } || status=$?
  sh otel/demo.sh reset
  [ "$status" -eq 0 ] || exit "$status"
done
unset CAPSULE_EMIT_SPEC
echo "== all checks passed"
