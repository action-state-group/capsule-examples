#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# The repository's full check, the same jobs CI runs:
#   1. the claims dataset check and its self-test;
#   2. the claims agent over every claim and every OpenTelemetry quickstart,
#      on Python 3.10 and 3.13, against the latest capsule-emit release;
#   3. the same against capsule-emit main, resolved once at the start.
# Needs uv (https://docs.astral.sh/uv/) to find the two interpreters:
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

spec=$(sh .github/scripts/resolve-capsule-emit-main.sh)
for version in 3.10 3.13; do
  python=$(uv python find --no-project "$version")
  for option in agent N 1 2 3; do
    echo "== $option on the latest capsule-emit release ($python)"
    env -u CAPSULE_EMIT_SPEC PYTHON="$python" sh otel/run.sh "$option"
    echo "== $option on capsule-emit main ($python)"
    CAPSULE_EMIT_SPEC="$spec" PYTHON="$python" sh otel/run.sh "$option"
  done
done
echo "== all checks passed"
