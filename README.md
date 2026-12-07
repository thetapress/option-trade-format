# Option Trade Format (OTF)

OTF is an open format for sharing one complete suggested option trade. An author writes the trade once. Anyone can then import it into a broker platform, price it again against live quotes, and place the order.

It covers single-leg and multi-leg strategies on US stocks, ETFs, indexes and futures, including share and futures legs.

The same trade has two forms. The compact form fits in a chat message:

```
OTF1 SPY x2 +1 2027-01-15 600C -1 2027-01-15 610C @4.2db tif=day
```

The JSON form is for systems, and can also carry the rationale, quotes and analytics:

```json
{
  "otf": "1.0",
  "strategy": "bull-call-spread",
  "underlying": { "symbol": "SPY", "type": "equity" },
  "quantity": 2,
  "legs": [
    { "type": "option", "action": "buy", "ratio": 1, "expiration": "2027-01-15", "strike": 600, "right": "call" },
    { "type": "option", "action": "sell", "ratio": 1, "expiration": "2027-01-15", "strike": 610, "right": "call" }
  ],
  "entry": { "type": "limit", "price": 4.2, "effect": "debit", "tif": "day" }
}
```

Both say: buy two SPY 600/610 call spreads expiring 2027-01-15 for a net debit of 4.20, as a day order.

A compact leg can also be an OCC symbol copied from a broker platform, such as `+1 SPY270115C00600000`.

## Contents

| Path | What it is |
|---|---|
| `spec/otf-1.0.md` | The specification. Start here. |
| `schema/otf-1.0.schema.json` | JSON Schema (draft 2020-12) for the JSON form. |
| `examples/` | Nine trades, each as `.otf.json` and as compact `.otf.txt`. |
| `otf/` | Reference validator and converter in Python. |
| `tests/` | Tests for the reference implementation and the examples. |

## Reference tool

The tool needs Python 3.10 or later and the `jsonschema` package.

```bash
pip install -e ".[dev]"

python -m otf validate examples/*.otf.json
python -m otf to-compact examples/iron-condor.otf.json
python -m otf from-compact "OTF1 SPY +1 2027-01-15 600C -1 2027-01-15 610C @4.2db"

pytest
```

The `validate` command exits with 0 when every file is valid, 1 when a file breaks a rule, and 2 when a file cannot be read. Each problem is reported with its location and the rule from section 6 of the specification:

```
bad.json: /legs: [V7] leg ratios must have no common divisor; scale 'quantity' instead
```

The same functions are available from Python:

```python
from otf import validate, to_compact, from_compact

doc = from_compact("OTF1 SPY +1 2027-01-15 600C @9.8db")
issues = validate(doc)   # an empty list means the document is valid
text = to_compact(doc)
```

## Design choices

- **The legs are the only authority.** Strategy names, OCC symbols, quotes and analytics are informational. A receiver never uses them to choose what to trade.
- **Prices are never negative.** A net price always comes with an effect of `debit`, `credit` or `even`, so a sign error cannot turn a credit into a debit.
- **One representation for each trade.** Ratios are in lowest terms and the compact form has a canonical spelling, so two copies of a trade can be compared as text.
- **A trade is a suggestion.** The specification requires a receiver to price the trade again from live data and to get the user's approval before sending an order.

## Status

Version 1.0 is a draft. It covers opening trades only. Trades that close, roll or adjust a position are left for a later version.
