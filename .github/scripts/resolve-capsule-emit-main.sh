#!/bin/sh
# SPDX-License-Identifier: Apache-2.0
# Resolve capsule-emit main to a full commit SHA, report it on stderr, and
# print the pip requirement that installs exactly that commit. Fails, naming
# the step, when main cannot be resolved.
set -eu

repo=https://github.com/action-state-group/capsule-emit
sha=$(git ls-remote "$repo" refs/heads/main | cut -f1)
case "$sha" in
  [0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f][0-9a-f]*) ;;
  *) echo "resolve capsule-emit main: could not resolve refs/heads/main of $repo (got '$sha')" >&2; exit 1 ;;
esac
if [ "${#sha}" -ne 40 ]; then
  echo "resolve capsule-emit main: '$sha' is not a full SHA" >&2
  exit 1
fi
echo "capsule-emit main: $repo @ $sha" >&2
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  echo "capsule-emit main: $repo @ \`$sha\`" >>"$GITHUB_STEP_SUMMARY"
fi
echo "capsule-emit[otel] @ git+$repo@$sha#subdirectory=python"
