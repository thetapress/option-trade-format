"""Convert between OTF JSON documents and the one-line compact form.

Implements specification section 7. The compact form carries the core of a
trade (everything needed to import, reprice and execute it). Informational
members are dropped; see ``core``.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

HEADER = "OTF1"
VERSION = "1.0"

_UNDERLYING = re.compile(r"^([\^/]?)([A-Z0-9][A-Z0-9.]{0,9})(?:@([A-Z][A-Z0-9]{0,9}))?$")
_QUANTITY = re.compile(r"^X([1-9][0-9]*)$")
_LEG_START = re.compile(r"^([+-])([1-9][0-9]*)$")
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_MONTH = re.compile(r"^\d{4}-\d{2}$")
_STRIKE = re.compile(r"^(\d+(?:\.\d+)?)([CP])$")
_DTE = re.compile(r"^(\d+)DTE$")
_DELTA = re.compile(r"^(\d+(?:\.\d+)?)D([CP])$")
_OFFSET = re.compile(r"^L([1-9]\d*)([+-])(\d+(?:\.\d+)?)([CP])$")
_OCC = re.compile(r"^([A-Z0-9]{1,6})(\d{2})(\d{2})(\d{2})([CP])(\d{8})$")
_PRICE = re.compile(r"^@(\d+(?:\.\d+)?)(DB|CR)$")
_NUMBER = re.compile(r"^\d+(?:\.\d+)?$")

_PREFIX_TO_TYPE = {"": "equity", "^": "index", "/": "future"}
_TYPE_TO_PREFIX = {v: k for k, v in _PREFIX_TO_TYPE.items()}

# Members that have no compact representation.
_INFORMATIONAL_TOP = ("id", "created", "author", "strategy", "thesis", "analytics")
_INFORMATIONAL_LEG = ("quote", "occ")


class CompactError(ValueError):
    """The compact string does not follow the grammar."""


def _fmt(value) -> str:
    """Format a number as a plain decimal with no exponent or trailing zeros."""
    text = format(Decimal(str(value)), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def _num(text: str, what: str):
    if not _NUMBER.match(text):
        raise CompactError(f"{what}: {text!r} is not a non-negative decimal number")
    try:
        value = Decimal(text)
    except InvalidOperation:  # pragma: no cover - guarded by the regex
        raise CompactError(f"{what}: {text!r} is not a number") from None
    return int(value) if value == value.to_integral_value() else float(value)


def _int(text: str, what: str) -> int:
    if not text.isdigit():
        raise CompactError(f"{what}: {text!r} is not a whole number")
    return int(text)


def _strip_extensions(obj: dict) -> dict:
    return {k: v for k, v in obj.items() if not k.startswith("x-")}


def core(doc: dict) -> dict:
    """Return a copy of ``doc`` holding only what the compact form can carry."""
    out = _strip_extensions(doc)
    for member in _INFORMATIONAL_TOP:
        out.pop(member, None)
    out["otf"] = VERSION
    if out.get("kind") == "trade":
        del out["kind"]
    out["underlying"] = _strip_extensions(doc["underlying"])
    out["legs"] = [
        {k: v for k, v in _strip_extensions(leg).items() if k not in _INFORMATIONAL_LEG}
        for leg in doc["legs"]
    ]
    for member in ("entry", "exit", "reference"):
        if member in out:
            out[member] = _strip_extensions(out[member])
    if "exit" in out:
        out["exit"].pop("note", None)
        if not out["exit"]:
            del out["exit"]
    return out


# --------------------------------------------------------------------------
# JSON -> compact


def _target(target: dict) -> str:
    return f"{_fmt(target['percent'])}%" if "percent" in target else _fmt(target["amount"])


def _option_tokens(leg: dict) -> list:
    right = leg["right"][0].upper()
    if "expiration" in leg:
        expiration = leg["expiration"]
    else:
        expiration = f"{leg['expirationBy']['dte']}dte"
    if "strike" in leg:
        strike = _fmt(leg["strike"]) + right
    elif "delta" in leg["strikeBy"]:
        strike = f"{_fmt(leg['strikeBy']['delta'])}d{right}"
    else:
        offset = Decimal(str(leg["strikeBy"]["offset"]))
        sign = "-" if offset < 0 else "+"
        strike = f"L{leg['strikeBy']['leg']}{sign}{_fmt(abs(offset))}{right}"
    return [expiration, strike]


def to_compact(doc: dict) -> str:
    """Render a valid OTF document as its canonical compact string."""
    underlying = doc["underlying"]
    token = _TYPE_TO_PREFIX[underlying["type"]] + underlying["symbol"]
    if "exchange" in underlying:
        token += "@" + underlying["exchange"]
    tokens = [HEADER, token]

    if "quantity" in doc:
        tokens.append(f"x{doc['quantity']}")

    for leg in doc["legs"]:
        tokens.append(("+" if leg["action"] == "buy" else "-") + str(leg["ratio"]))
        if leg["type"] == "stock":
            tokens.append("STK")
        elif leg["type"] == "future":
            tokens += ["FUT", leg["contract"]]
        else:
            tokens += _option_tokens(leg)
            if "root" in leg:
                tokens.append(f"root={leg['root']}")
            if "contract" in leg:
                tokens.append(f"fut={leg['contract']}")
        if "multiplier" in leg:
            tokens.append(f"mult={_fmt(leg['multiplier'])}")

    entry = doc.get("entry")
    if entry:
        if entry["type"] == "market":
            tokens.append("@mkt")
        elif entry["effect"] == "even":
            tokens.append("@even")
        else:
            tokens.append(f"@{_fmt(entry['price'])}{'db' if entry['effect'] == 'debit' else 'cr'}")
        for key, member in (("worst", "worstPrice"), ("tif", "tif"), ("until", "validUntil"),
                            ("undmin", "underlyingMin"), ("undmax", "underlyingMax")):
            if member in entry:
                value = entry[member]
                tokens.append(f"{key}={value if isinstance(value, str) else _fmt(value)}")

    exit_plan = doc.get("exit", {})
    for key, member in (("tp", "profitTarget"), ("sl", "stopLoss")):
        if member in exit_plan:
            tokens.append(f"{key}={_target(exit_plan[member])}")
    for key, member in (("above", "underlyingAbove"), ("below", "underlyingBelow")):
        if member in exit_plan:
            tokens.append(f"{key}={_fmt(exit_plan[member])}")
    if "byDate" in exit_plan:
        tokens.append(f"by={exit_plan['byDate']}")
    if "dte" in exit_plan:
        tokens.append(f"dte={exit_plan['dte']}")

    reference = doc.get("reference")
    if reference:
        if "underlyingPrice" in reference:
            tokens.append(f"ref={_fmt(reference['underlyingPrice'])}")
        tokens.append(f"asof={reference['asOf']}")

    if "currency" in doc:
        tokens.append(f"ccy={doc['currency']}")

    return " ".join(tokens)


# --------------------------------------------------------------------------
# compact -> JSON


def _parse_target(value: str, key: str) -> dict:
    if value.endswith("%"):
        return {"percent": _num(value[:-1], key)}
    return {"amount": _num(value, key)}


def _split_attr(token: str):
    key, sep, value = token.partition("=")
    if not sep or not key or not value:
        raise CompactError(f"unexpected token {token!r}")
    return key.lower(), value


def from_compact(text: str) -> dict:
    """Parse a compact string into an OTF document. Validate the result separately."""
    tokens = text.split()
    if len(tokens) < 2 or tokens[0].upper() != HEADER:
        raise CompactError(f"a compact trade starts with {HEADER!r} and an underlying")

    match = _UNDERLYING.match(tokens[1].upper())
    if not match:
        raise CompactError(f"invalid underlying {tokens[1]!r}")
    prefix, symbol, exchange = match.groups()
    underlying = {"symbol": symbol, "type": _PREFIX_TO_TYPE[prefix]}
    if exchange:
        underlying["exchange"] = exchange
    doc: dict = {"otf": VERSION, "underlying": underlying}

    pos = 2
    if pos < len(tokens) and (match := _QUANTITY.match(tokens[pos].upper())):
        doc["quantity"] = int(match.group(1))
        pos += 1

    def take(what: str) -> str:
        nonlocal pos
        if pos >= len(tokens):
            raise CompactError(f"expected {what} but the string ended")
        pos += 1
        return tokens[pos - 1]

    # Legs.
    legs = []
    while pos < len(tokens) and (match := _LEG_START.match(tokens[pos])):
        pos += 1
        leg: dict = {
            "type": "option",
            "action": "buy" if match.group(1) == "+" else "sell",
            "ratio": int(match.group(2)),
        }
        from_occ = False
        head = take("a leg instrument").upper()
        if head == "STK":
            leg["type"] = "stock"
        elif head == "FUT":
            leg["type"] = "future"
            month = take("a contract month")
            if not _MONTH.match(month):
                raise CompactError(f"invalid contract month {month!r}")
            leg["contract"] = month
        elif _DATE.match(head) or _DTE.match(head):
            if dte := _DTE.match(head):
                leg["expirationBy"] = {"dte": int(dte.group(1))}
            else:
                leg["expiration"] = head
            token = take("a strike such as 450C").upper()
            if strike := _STRIKE.match(token):
                leg["strike"] = _num(strike.group(1), "strike")
            elif strike := _DELTA.match(token):
                delta = _num(strike.group(1), "delta")
                if not 0 < delta < 1:
                    raise CompactError(
                        f"invalid delta in {tokens[pos - 1]!r}; write delta as a fraction, e.g. 0.16dP"
                    )
                leg["strikeBy"] = {"delta": delta}
            elif strike := _OFFSET.match(token):
                offset = _num(strike.group(3), "offset")
                leg["strikeBy"] = {
                    "leg": int(strike.group(1)),
                    "offset": -offset if strike.group(2) == "-" and offset else offset,
                }
            else:
                raise CompactError(
                    f"invalid strike {tokens[pos - 1]!r}; expected e.g. 450C, 0.16dP or L1-5P"
                )
            leg["right"] = "call" if token[-1] == "C" else "put"
        elif occ := _OCC.match(head):
            # An OCC symbol with its padding spaces removed, e.g. SPY270115C00610000.
            if underlying["type"] == "future":
                raise CompactError(f"OCC symbol {tokens[pos - 1]!r} is not allowed for futures options")
            root, yy, mm, dd, right, thousandths = occ.groups()
            leg["expiration"] = f"20{yy}-{mm}-{dd}"
            leg["strike"] = _num(_fmt(Decimal(thousandths) / 1000), "strike")
            leg["right"] = "call" if right == "C" else "put"
            if root != symbol:
                leg["root"] = root
            from_occ = True
        else:
            raise CompactError(f"invalid leg instrument {tokens[pos - 1]!r}")

        while pos < len(tokens) and "=" in tokens[pos]:
            key, value = _split_attr(tokens[pos])
            if key == "root" and from_occ:
                raise CompactError("'root' is not allowed after an OCC symbol, which already names the root")
            if key == "root" and leg["type"] == "option":
                leg["root"] = value.upper()
            elif key == "fut" and leg["type"] == "option":
                if not _MONTH.match(value):
                    raise CompactError(f"invalid contract month {value!r}")
                leg["contract"] = value
            elif key == "mult" and leg["type"] != "stock":
                leg["multiplier"] = _num(value, "mult")
            else:
                break  # a trade attribute; handled below
            pos += 1
        legs.append(leg)
    if not legs:
        raise CompactError("expected at least one leg such as '+1 2027-01-15 450C'")
    doc["legs"] = legs
    if any("expirationBy" in leg or "strikeBy" in leg for leg in legs):
        doc["kind"] = "template"

    # Entry price.
    entry: dict = {}
    if pos < len(tokens) and tokens[pos].startswith("@"):
        token = tokens[pos].upper()
        pos += 1
        if token == "@MKT":
            entry["type"] = "market"
        elif token == "@EVEN":
            entry.update(type="limit", price=0, effect="even")
        elif match := _PRICE.match(token):
            entry.update(
                type="limit",
                price=_num(match.group(1), "price"),
                effect="debit" if match.group(2) == "DB" else "credit",
            )
        else:
            raise CompactError(f"invalid price {tokens[pos - 1]!r}; expected e.g. @1.25db, @1.25cr, @even or @mkt")

    # Trade attributes.
    exit_plan: dict = {}
    reference: dict = {}
    seen = set()
    for token in tokens[pos:]:
        key, value = _split_attr(token)
        if key in seen:
            raise CompactError(f"attribute {key!r} appears twice")
        seen.add(key)
        if key in ("worst", "tif", "until", "undmin", "undmax"):
            if not entry:
                raise CompactError(f"{key!r} requires a price token such as @1.25db")
            if key == "worst":
                entry["worstPrice"] = _num(value, key)
            elif key == "tif":
                entry["tif"] = value.lower()
            elif key == "until":
                entry["validUntil"] = value.upper()
            elif key == "undmin":
                entry["underlyingMin"] = _num(value, key)
            else:
                entry["underlyingMax"] = _num(value, key)
        elif key == "tp":
            exit_plan["profitTarget"] = _parse_target(value, key)
        elif key == "sl":
            exit_plan["stopLoss"] = _parse_target(value, key)
        elif key == "above":
            exit_plan["underlyingAbove"] = _num(value, key)
        elif key == "below":
            exit_plan["underlyingBelow"] = _num(value, key)
        elif key == "by":
            exit_plan["byDate"] = value
        elif key == "dte":
            exit_plan["dte"] = _int(value, key)
        elif key == "ref":
            reference["underlyingPrice"] = _num(value, key)
        elif key == "asof":
            reference["asOf"] = value.upper()
        elif key == "ccy":
            doc["currency"] = value.upper()
        elif key in ("root", "fut", "mult"):
            raise CompactError(f"leg attribute {key!r} must directly follow its leg")
        else:
            raise CompactError(f"unknown attribute {key!r}")

    if entry:
        doc["entry"] = entry
    if exit_plan:
        doc["exit"] = exit_plan
    if reference:
        if "asOf" not in reference:
            raise CompactError("'ref' requires 'asof'")
        doc["reference"] = reference
    return doc
