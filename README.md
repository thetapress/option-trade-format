# Option Trade Format (OTF)

OTF is an open format for sharing one complete suggested option trade. An author writes the trade once. Anyone can then import it into a broker platform that supports the format, price it again against live quotes, and place the order.

It covers single-leg and multi-leg strategies on US stocks, ETFs, indexes and futures, including share and futures legs.

## Why OTF?

### Where OTF fits in

Existing standards each cover one part of the problem:

- **OCC symbols** identify individual contracts.
- **FIX** handles institutional order routing.
- **thinkorswim strings and OptionStrat URLs** share trades within a single vendor.

OTF sits in the middle. It is a vendor-neutral schema that pairs a human-readable compact string with a strict JSON payload.

It also adds features retail traders actually share, such as `45dte` or `0.16dP` templates, exit targets, and reference spot prices. None of this locks the trade to one broker.

## Example

Here is a suggested trade as an analysis tool shows it: an iron condor on QQQ that expires on 15 January 2027.

![Payoff chart of a QQQ iron condor with strikes 565, 580, 680 and 695](docs/qqq-iron-condor.png)

The chart tells a person everything about the trade. OTF carries the same trade as data, in two forms.

### Compact form

The compact form is one line that fits in a chat message:

```
OTF1 QQQ x1 +1 2027-01-15 565P -1 2027-01-15 580P -1 2027-01-15 680C +1 2027-01-15 695C @5.43cr tp=75% ref=643.89 asof=2026-12-07T12:00:00-05:00
```

Read it from left to right:

| Token | Meaning |
|---|---|
| `OTF1` | Format and major version. |
| `QQQ` | The underlying. |
| `x1` | One condor. |
| `+1 2027-01-15 565P` | Buy 1 put, strike 565. |
| `-1 2027-01-15 580P` | Sell 1 put, strike 580. |
| `-1 2027-01-15 680C` | Sell 1 call, strike 680. |
| `+1 2027-01-15 695C` | Buy 1 call, strike 695. |
| `@5.43cr` | Limit order for a net credit of 5.43, which is the $543.00 on the chart. |
| `tp=75%` | Take profit at 75% of the credit, which is $407.25. |
| `ref=643.89` | QQQ traded at 643.89 when the trade was priced. |
| `asof=…` | The time of that price, 12:00 Eastern. |

A leg can also be an OCC symbol copied from a broker platform, such as `+1 QQQ270115P00565000`.

### JSON form

The JSON form is for systems. It holds the same trade, and can also carry the rationale and the figures from the chart:

```json
{
  "otf": "1.0",
  "created": "2026-12-07T12:00:00-05:00",
  "strategy": "iron-condor",
  "thesis": "Neutral to the trend. This trade ranks on what it is expected to make for each dollar of risk.",
  "underlying": { "symbol": "QQQ", "type": "equity" },
  "quantity": 1,
  "legs": [
    { "type": "option", "action": "buy", "ratio": 1, "expiration": "2027-01-15", "strike": 565, "right": "put" },
    { "type": "option", "action": "sell", "ratio": 1, "expiration": "2027-01-15", "strike": 580, "right": "put" },
    { "type": "option", "action": "sell", "ratio": 1, "expiration": "2027-01-15", "strike": 680, "right": "call" },
    { "type": "option", "action": "buy", "ratio": 1, "expiration": "2027-01-15", "strike": 695, "right": "call" }
  ],
  "entry": { "type": "limit", "price": 5.43, "effect": "credit" },
  "exit": { "profitTarget": { "percent": 75 } },
  "reference": { "asOf": "2026-12-07T12:00:00-05:00", "underlyingPrice": 643.89 },
  "analytics": {
    "maxProfit": 543,
    "maxLoss": 957,
    "breakevens": [574.57, 685.43],
    "pop": 0.61,
    "x-beta-weighted-delta": -46.88
  }
}
```

How the chart maps to the document:

| On the chart | In the document |
|---|---|
| QQQ iron condor, 15 Jan, 565/580/680/695 | `underlying`, `strategy` and the four `legs` |
| Credit $543.00 | `entry.price` of 5.43 with an `effect` of `credit`, and `analytics.maxProfit` |
| Max loss $957.00 | `analytics.maxLoss` |
| POP 61% | `analytics.pop` |
| Break-even 574.57 and 685.43 | `analytics.breakevens` |
| Take profit at 75% | `exit.profitTarget` |
| Spot 643.89, as priced at 12:00 ET | `reference` |
| Beta-weighted delta −46.88 | `analytics.x-beta-weighted-delta`, an extension member |

Only the `legs` decide what is traded. The entry price and the analytics are the author's figures at 12:00. A receiver prices the trade again from live quotes before it shows an order to the user.

This trade is in the repository as `examples/qqq-iron-condor.otf.json` and `examples/qqq-iron-condor.otf.txt`.

## Templates

A trade does not have to fix its contracts. An author can give a number of days to expiration, a delta, or an offset from another leg, and the receiver chooses the contracts when the trade is imported:

```
OTF1 SPY -1 45dte 0.16dP +1 45dte L1-5P @0.8cr tp=50%
```

This says: on SPY, about 45 days out, sell the put nearest 16 delta and buy the put 5 points below it, for a credit of at least 0.80. Take profit at 50%.

| Token | Meaning |
|---|---|
| `45dte` | The expiration nearest 45 days away. |
| `0.16dP` | The put nearest 16 delta. Delta is written as a fraction. |
| `L1-5P` | The put 5 points below the strike of leg 1. |

Two receivers can pick different contracts from the same template, because delta depends on the pricing model and the moment of the quote. Use fixed strikes and dates when everyone must trade the same contracts.

## Contents

| Path | What it is |
|---|---|
| `spec/otf-1.0.md` | The specification. Start here. |
| `schema/otf-1.0.schema.json` | JSON Schema (draft 2020-12) for the JSON form. |
| `examples/` | Twelve trades, each as `.otf.json` and as compact `.otf.txt`. |
| `otf/` | Reference validator and converter in Python. |
| `tests/` | Tests for the reference implementation and the examples. |
| `viewer/` | A single-file viewer that draws one trade, and its tests. |
| `AGENTS.md` | A guide for AI agents that add OTF support to a product. |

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

## Viewer

The viewer is live: **https://thetapress.github.io/option-trade-format/viewer/**

To see a trade, put its compact form after the `#` in the address. Try it:

[View the QQQ iron condor from the example above](https://thetapress.github.io/option-trade-format/viewer/#OTF1%20QQQ%20x1%20%2B1%202027-01-15%20565P%20-1%202027-01-15%20580P%20-1%202027-01-15%20680C%20%2B1%202027-01-15%20695C%20%405.43cr%20tp%3D75%25%20ref%3D643.89%20asof%3D2026-12-07T12%3A00%3A00-05%3A00)

The viewer is a single file: `viewer/index.html`. It uses plain HTML, CSS and JavaScript, with no build step and no packages to install. Open the file from disk and it works. It also works from a USB stick, or from any web server you choose. The page loads nothing from the network and sends your trade nowhere.

```bash
open viewer/index.html      # macOS
xdg-open viewer/index.html  # Linux
```

The hosted copy is the same file, published from this repository by GitHub Pages. You can also copy the file and serve it yourself.

### What it shows

Paste a trade into the box, drop a `.otf.json` or `.otf.txt` file on the page, or press one of the three example buttons. The viewer reads the trade and then draws two things:

- The payoff at expiration, with the strikes, the reference price, the exit levels and any exit target. The chart's description names the maximum profit, the maximum loss and the break-even prices. The entry price is shown in the details panel.
- The details: every leg, the entry, the exit plan, and the reference price with the time it was taken.

Press **Copy link** to share a trade. The trade goes after the `#` in the address, so the link opens the same trade on any copy of the file. Browsers keep that part of the address to themselves, so the server that hosts the file never sees the trade.

### What it does not do

- **It is not a validator.** The viewer reads what it can and reports the rest. `python -m otf validate` is the authority on whether a trade follows the specification.
- **It shows the author's snapshot.** It never asks for live prices, so the chart can differ from your broker's chart.
- **It draws the payoff at expiration only.** There is no curve over time.
- **A calendar spread and a template get no curve.** A calendar spread holds legs with two expirations. A template picks its contracts when the trade is imported. The viewer shows both as details.
- **It never places an order.**

The viewer is tested with Node's own test runner. Node 22 or later is enough:

```bash
node --test viewer/tests/*.test.mjs
```

## Implementing OTF with an AI agent

If you use an AI coding agent to add OTF support to your product, point it at `AGENTS.md`. That file is written for agents. It covers:

- What the format can express, with the specification section for each feature.
- The rules that implementations most often get wrong.
- Step-by-step guides for writing OTF and for reading it.
- Hints for parsing the compact form.
- How to test the result against the example files and the reference tool.

A prompt like this is enough to start:

```
Read AGENTS.md and spec/otf-1.0.md in the option-trade-format repository.
Add support for importing OTF trades into our order ticket, and check
the result against the files in examples/.
```

The specification stays the authority. `AGENTS.md` is a guide to it, and says so.

## Design choices

- **The legs are the only authority.** Strategy names, OCC symbols, quotes and analytics are informational. A receiver never uses them to choose what to trade.
- **Prices are never negative.** A net price always comes with an effect of `debit`, `credit` or `even`, so a sign error cannot turn a credit into a debit.
- **One representation for each trade.** Ratios are in lowest terms and the compact form has a canonical spelling, so two copies of a trade can be compared as text.
- **Templates are labeled.** A document that leaves a strike or expiration to the receiver has a `kind` of `template`, so it is never mistaken for a fixed trade.
- **A trade is a suggestion.** The specification requires a receiver to price the trade again from live data and to get the user's approval before sending an order.

## Status

Version 1.0 is a draft. It covers opening trades only. Trades that close, roll or adjust a position are left for a later version.

## License

The specification, schema, examples and reference code are released under the MIT License. See `LICENSE`.
