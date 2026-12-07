"""Validate an OTF 1.0 trade document.

Structural rules come from the JSON Schema. The semantic rules of
specification section 6 (V1 to V14) are implemented here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from functools import cache, reduce
from math import gcd
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "schema" / "otf-1.0.schema.json"
SUPPORTED_MAJOR = 1
SUPPORTED_MINOR = 0
DEFAULT_MULTIPLIER = 100


@dataclass(frozen=True)
class Issue:
    """One reason a document is not valid."""

    path: str  # JSON Pointer-like location, "" for the document root
    rule: str  # "schema" or the specification rule id, e.g. "V3"
    message: str

    def __str__(self) -> str:
        return f"{self.path or '/'}: [{self.rule}] {self.message}"


@cache
def _schema_validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    return Draft202012Validator(schema)


def _dec(value) -> Decimal:
    return Decimal(str(value))


def _pointer(parts) -> str:
    return "".join(f"/{p}" for p in parts)


def _leaf_errors(error):
    """Yield the most specific schema errors under an if/then or oneOf error."""
    if error.context:
        for sub in error.context:
            yield from _leaf_errors(sub)
    else:
        yield error


def leg_multiplier(leg: dict, underlying_type: str):
    """Return the contract multiplier of a leg, or None when it is missing."""
    if leg["type"] == "stock":
        return Decimal(1)
    if "multiplier" in leg:
        return _dec(leg["multiplier"])
    if underlying_type == "future":
        return None
    return Decimal(DEFAULT_MULTIPLIER)


def occ_symbol(root: str, expiration: str, right: str, strike) -> str:
    """Build the 21-character OCC (OSI) symbol for an option."""
    yymmdd = expiration[2:4] + expiration[5:7] + expiration[8:10]
    thousandths = int(_dec(strike) * 1000)
    return f"{root:<6}{yymmdd}{right[0].upper()}{thousandths:08d}"


def _instrument_key(leg: dict, underlying_symbol: str):
    if leg["type"] == "stock":
        return ("stock",)
    if leg["type"] == "future":
        return ("future", leg["contract"])
    return (
        "option",
        leg.get("root", underlying_symbol),
        leg.get("contract"),
        leg["expiration"],
        _dec(leg["strike"]),
        leg["right"],
    )


def validate(doc) -> list[Issue]:
    """Return every reason ``doc`` is not a valid OTF document. Empty means valid."""
    if not isinstance(doc, dict):
        return [Issue("", "schema", "document must be a JSON object")]

    version = doc.get("otf")
    newer_minor = False
    if isinstance(version, str) and version.count(".") == 1:
        major, _, minor = version.partition(".")
        if major.isdigit() and int(major) != SUPPORTED_MAJOR:
            return [Issue("/otf", "V1", f"unsupported major version {version!r}")]
        newer_minor = minor.isdigit() and int(minor) > SUPPORTED_MINOR

    issues = []
    for top in _schema_validator().iter_errors(doc):
        for error in _leaf_errors(top):
            # A newer minor version may add members this implementation does not know.
            if newer_minor and error.validator == "additionalProperties":
                continue
            issues.append(Issue(_pointer(error.absolute_path), "schema", error.message))
    if issues:
        return sorted(set(issues), key=lambda i: (i.path, i.message))

    return _semantic_issues(doc)


def _semantic_issues(doc: dict) -> list[Issue]:
    issues: list[Issue] = []

    def add(path: str, rule: str, message: str) -> None:
        issues.append(Issue(path, rule, message))

    underlying = doc["underlying"]
    utype = underlying["type"]
    legs = doc["legs"]
    options = [(i, leg) for i, leg in enumerate(legs) if leg["type"] == "option"]

    # V2: an option trade has at least one option leg.
    if not options:
        add("/legs", "V2", "at least one leg must be an option")

    # V3: leg types allowed for the underlying type.
    for i, leg in enumerate(legs):
        if leg["type"] == "stock" and utype != "equity":
            add(f"/legs/{i}", "V3", "stock legs require an equity underlying")
        if leg["type"] == "future" and utype != "future":
            add(f"/legs/{i}", "V3", "future legs require a future underlying")

    # V4: futures options name their contract and multiplier; others never name a contract.
    for i, leg in options:
        if utype == "future":
            for member in ("contract", "multiplier"):
                if member not in leg:
                    add(f"/legs/{i}", "V4", f"futures options require {member!r}")
            if "occ" in leg:
                add(f"/legs/{i}/occ", "V4", "futures options have no OCC symbol")
        elif "contract" in leg:
            add(f"/legs/{i}/contract", "V4", "only futures options name a contract")

    # V5: expirations are real calendar dates.
    expirations = []
    for i, leg in options:
        try:
            expirations.append(date.fromisoformat(leg["expiration"]))
        except ValueError:
            add(f"/legs/{i}/expiration", "V5", f"{leg['expiration']!r} is not a calendar date")

    # V6: no instrument appears in two legs.
    seen = {}
    for i, leg in enumerate(legs):
        key = _instrument_key(leg, underlying["symbol"])
        if key in seen:
            add(f"/legs/{i}", "V6", f"same instrument as leg {seen[key]}")
        else:
            seen[key] = i

    # V7: ratios are in lowest terms.
    if reduce(gcd, (leg["ratio"] for leg in legs)) != 1:
        add("/legs", "V7", "leg ratios must have no common divisor; scale 'quantity' instead")

    # V8: every option leg has the same multiplier.
    multipliers = {leg_multiplier(leg, utype) for _, leg in options} - {None}
    if len(multipliers) > 1:
        add("/legs", "V8", "all option legs must share one multiplier")

    # V9: an OCC symbol agrees with the leg it is attached to.
    for i, leg in options:
        if "occ" in leg and utype != "future":
            expected = occ_symbol(
                leg.get("root", underlying["symbol"]),
                leg["expiration"],
                leg["right"],
                leg["strike"],
            )
            if leg["occ"] != expected:
                add(f"/legs/{i}/occ", "V9", f"does not match the leg; expected {expected!r}")

    # V10 to V12: entry.
    entry = doc.get("entry", {})
    if entry.get("type") == "limit":
        price, effect = _dec(entry["price"]), entry["effect"]
        if (price == 0) != (effect == "even"):
            add("/entry", "V10", "price is 0 exactly when effect is 'even'")
        if "worstPrice" in entry:
            worst = _dec(entry["worstPrice"])
            if effect == "debit" and worst < price:
                add("/entry/worstPrice", "V11", "for a debit, worstPrice must be at least price")
            if effect == "credit" and worst > price:
                add("/entry/worstPrice", "V11", "for a credit, worstPrice must be at most price")
            if effect == "even":
                add("/entry/worstPrice", "V11", "worstPrice is not allowed with effect 'even'")
    if "underlyingMin" in entry and "underlyingMax" in entry:
        if _dec(entry["underlyingMin"]) > _dec(entry["underlyingMax"]):
            add("/entry", "V12", "underlyingMin must not exceed underlyingMax")

    # V13: timestamps are ordered.
    times = {}
    for name, value in (
        ("created", doc.get("created")),
        ("asOf", doc.get("reference", {}).get("asOf")),
        ("validUntil", entry.get("validUntil")),
    ):
        if value is not None:
            try:
                times[name] = datetime.fromisoformat(value.replace("Z", "+00:00"))
            except ValueError:
                add("", "V13", f"{name} {value!r} is not a valid date-time")
    if "validUntil" in times:
        for earlier in ("created", "asOf"):
            if earlier in times and times["validUntil"] <= times[earlier]:
                add("/entry/validUntil", "V13", f"validUntil must be later than {earlier}")

    # V14: the exit plan fits inside the life of the options.
    exit_plan = doc.get("exit", {})
    if "byDate" in exit_plan:
        try:
            by_date = date.fromisoformat(exit_plan["byDate"])
        except ValueError:
            add("/exit/byDate", "V5", f"{exit_plan['byDate']!r} is not a calendar date")
        else:
            if expirations and by_date > max(expirations):
                add("/exit/byDate", "V14", "byDate is after the last option expiration")
    if entry.get("effect") == "even":
        for member in ("profitTarget", "stopLoss"):
            if "percent" in exit_plan.get(member, {}):
                add(f"/exit/{member}", "V14", "a percent target needs a non-zero entry price; use amount")
    if "underlyingAbove" in exit_plan and "underlyingBelow" in exit_plan:
        if _dec(exit_plan["underlyingBelow"]) >= _dec(exit_plan["underlyingAbove"]):
            add("/exit", "V14", "underlyingBelow must be less than underlyingAbove")

    return issues
