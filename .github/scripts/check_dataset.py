#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check claims-dataset/claims.json against its README's promises.

- It is labelled fictitious and Apache-2.0.
- No JSON float token anywhere; every money value is a decimal string with
  two places.
- Every claim has an id, policy id, loss date, amount and expected decision,
  and every reference resolves.
- Every path has at least one claim: clean approve, over-limit, lapsed policy,
  excluded peril, duplicate of a prior claim.
- The decision rules, applied here independently of the quickstarts' agent,
  reproduce every claim's expected decision, reason and payout.

Standard library only. ``--self-test`` also checks that broken copies fail.
"""
from __future__ import annotations

import copy
import json
import re
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

DATASET = Path(__file__).resolve().parents[2] / "claims-dataset" / "claims.json"
MONEY = re.compile(r"^(0|[1-9][0-9]*)\.[0-9]{2}$")
PATHS = {"clean_approve", "over_limit", "lapsed_policy", "excluded_peril", "duplicate_of_prior"}
DECISIONS = {"approve", "deny", "refer"}
CLAIM_FIELDS = ("claim_id", "policy_id", "loss_date", "peril", "amount", "expected")


def load(text: str) -> Any:
    def no_floats(token: str) -> Any:
        raise ValueError(f"number token {token!r}: amounts must be decimal strings")

    def unique_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        keys = [k for k, _ in pairs]
        if len(keys) != len(set(keys)):
            raise ValueError(f"repeated key in object with keys {keys}")
        return dict(pairs)

    return json.loads(text, parse_float=no_floats, parse_constant=no_floats, object_pairs_hook=unique_keys)


def expected_for(claim: dict[str, Any], data: dict[str, Any]) -> dict[str, Any]:
    """The decision rules in the README's order."""
    policy = next(p for p in data["policies"] if p["policy_id"] == claim["policy_id"])
    if not policy["active"]:
        return {"decision": "deny", "reason": "policy_lapsed"}
    if claim["peril"] in policy["exclusions"]:
        return {"decision": "deny", "reason": "excluded_peril", "exclusion_code": claim["peril"]}
    window = data["rules"]["duplicate_window_days"]
    loss = date.fromisoformat(claim["loss_date"])
    for prior in data["prior_claims"]:
        if (
            prior["policy_id"] == claim["policy_id"]
            and prior["peril"] == claim["peril"]
            and abs((loss - date.fromisoformat(prior["loss_date"])).days) <= window
        ):
            return {"decision": "refer", "reason": "duplicate_of_prior", "duplicate_of": prior["claim_id"]}
    if Decimal(claim["amount"]) > Decimal(policy["coverage_limit"]):
        return {"decision": "refer", "reason": "over_limit"}
    payout = Decimal(claim["amount"]) - Decimal(policy["deductible"])
    return {"decision": "approve", "reason": "covered", "payout": f"{payout:.2f}"}


def check(data: Any) -> list[str]:
    errors: list[str] = []

    def money(value: Any, where: str) -> None:
        if not isinstance(value, str) or not MONEY.match(value):
            errors.append(f"{where}: {value!r} is not a decimal string with two places")

    if data.get("fictitious") is not True:
        errors.append("top level: fictitious must be true")
    if data.get("license") != "Apache-2.0":
        errors.append("top level: license must be Apache-2.0")
    policies = {p.get("policy_id"): p for p in data.get("policies", [])}
    exclusions = data.get("exclusions", {})
    for pid, policy in policies.items():
        money(policy.get("coverage_limit"), f"policy {pid} coverage_limit")
        money(policy.get("deductible"), f"policy {pid} deductible")
        if not isinstance(policy.get("active"), bool):
            errors.append(f"policy {pid}: active must be true or false")
        for code in policy.get("exclusions", []):
            if code not in exclusions:
                errors.append(f"policy {pid}: exclusion {code!r} is not in the exclusions table")
    priors = data.get("prior_claims", [])
    for prior in priors:
        money(prior.get("amount"), f"prior claim {prior.get('claim_id')} amount")
        if prior.get("policy_id") not in policies:
            errors.append(f"prior claim {prior.get('claim_id')}: unknown policy {prior.get('policy_id')!r}")
    ids = [c.get("claim_id") for c in data.get("claims", [])] + [p.get("claim_id") for p in priors]
    if len(ids) != len(set(ids)):
        errors.append("claim ids are not unique")
    seen_paths: set[str] = set()
    for claim in data.get("claims", []):
        cid = claim.get("claim_id")
        missing = [f for f in CLAIM_FIELDS if f not in claim]
        if missing:
            errors.append(f"claim {cid}: missing {missing}")
            continue
        money(claim["amount"], f"claim {cid} amount")
        try:
            date.fromisoformat(claim["loss_date"])
        except ValueError:
            errors.append(f"claim {cid}: loss_date {claim['loss_date']!r} is not YYYY-MM-DD")
            continue
        if claim["policy_id"] not in policies:
            errors.append(f"claim {cid}: unknown policy {claim['policy_id']!r}")
            continue
        expected = dict(claim["expected"])
        path = expected.pop("path", None)
        if path not in PATHS:
            errors.append(f"claim {cid}: path {path!r} is not one of {sorted(PATHS)}")
        else:
            seen_paths.add(path)
        if expected.get("decision") not in DECISIONS:
            errors.append(f"claim {cid}: decision {expected.get('decision')!r} is not one of {sorted(DECISIONS)}")
        if "payout" in expected:
            money(expected["payout"], f"claim {cid} expected payout")
        if errors:
            continue
        derived = expected_for(claim, data)
        if derived != expected:
            errors.append(f"claim {cid}: expected {expected} but the rules give {derived}")
    for path in sorted(PATHS - seen_paths):
        errors.append(f"no claim covers the {path} path")
    return errors


def self_test(text: str) -> list[str]:
    """Each broken copy must fail; returns the copies that wrongly passed."""
    base = load(text)
    claim = next(c for c in base["claims"] if c["claim_id"] == "C-1042")
    broken: dict[str, Any] = {}

    m = copy.deepcopy(base)
    next(c for c in m["claims"] if c["claim_id"] == "C-1042")["amount"] = "2250"
    broken["amount without two decimal places"] = m
    m = copy.deepcopy(base)
    m["claims"] = [c for c in m["claims"] if c["expected"]["path"] != "lapsed_policy"]
    broken["lapsed policy path removed"] = m
    m = copy.deepcopy(base)
    next(c for c in m["claims"] if c["claim_id"] == "C-1042")["expected"]["payout"] = "1250.01"
    broken["wrong expected payout"] = m
    m = copy.deepcopy(base)
    m["fictitious"] = False
    broken["not labelled fictitious"] = m

    wrong = [name for name, data in broken.items() if not check(data)]
    amount = f'"amount": "{claim["amount"]}"'
    bad_texts = {
        "float amount token": text.replace(amount, f'"amount": {claim["amount"]}', 1),
        "NaN amount token": text.replace(amount, '"amount": NaN', 1),
        "repeated amount key": text.replace(amount, f'{amount}, "amount": "1.00"', 1),
    }
    for name, bad in bad_texts.items():
        assert bad != text, name
        try:
            load(bad)
            wrong.append(name)
        except ValueError:
            pass
    return wrong


def main(argv: list[str]) -> int:
    text = DATASET.read_text(encoding="utf-8")
    try:
        data = load(text)
    except ValueError as exc:
        print(f"FAIL {DATASET}: {exc}")
        return 1
    errors = check(data)
    for error in errors:
        print(f"FAIL {error}")
    if errors:
        return 1
    print(f"ok: {DATASET.name}: {len(data['claims'])} claims cover all {len(PATHS)} paths; "
          "every expected decision matches the rules")
    if "--self-test" in argv:
        wrong = self_test(text)
        for name in wrong:
            print(f"FAIL self-test: a dataset with {name} passed the check")
        if wrong:
            return 1
        print("ok: self-test: every broken copy fails the check")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
