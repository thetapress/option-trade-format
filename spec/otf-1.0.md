# Option Trade Format (OTF) 1.0

Status: draft. Version: 1.0. Date: 2026-12-07.

## 1. Introduction

The Option Trade Format (OTF) describes one complete suggested option trade. An author writes the trade once. Any person or system can then import it into a broker platform, price it again against live quotes, and send the order.

A trade has one underlying and one or more legs. Legs can be options, shares of the underlying, or futures contracts.

OTF defines two forms of the same trade:

- **JSON form.** The full document. Systems exchange this form. The JSON Schema in `schema/otf-1.0.schema.json` defines its structure.
- **Compact form.** One line of text that people can read, type and paste into a chat message. It carries everything needed to place the trade. Section 7 defines it.

### 1.1 Scope

Version 1.0 covers:

- Options on US stocks and exchange-traded funds (ETFs), including contracts with adjusted deliverables.
- Index options such as SPX, NDX, RUT and VIX.
- Share legs combined with options, as in a covered call.
- Options on futures, and futures legs combined with those options.
- Templates, where the expiration or the strikes are chosen at import time. The author gives a number of days to expiration, a delta, or an offset from another leg.
- A suggested entry price, entry conditions, an exit plan, a market snapshot, and the author's rationale and analytics.

### 1.2 Out of scope

Version 1.0 does not cover:

- Trades that close, roll or adjust an existing position. Every leg opens a new position.
- Trades across more than one underlying.
- Fills, executions, positions and account data.
- Order routing instructions such as exchange selection.

## 2. Conventions

The keywords MUST, MUST NOT, SHOULD, SHOULD NOT and MAY are to be read as described in RFC 2119.

Three roles appear in this document:

- The **author** creates a trade document.
- The **receiver** is the software that reads it.
- The **user** is the person who decides whether to place the trade.

The following data types are used:

| Type | Definition |
|---|---|
| decimal | A JSON number. Authors MUST NOT use exponent notation. Receivers SHOULD parse it into a decimal type, not binary floating point. |
| date | A string `YYYY-MM-DD`. Dates are in the local time zone of the listing exchange. |
| month | A string `YYYY-MM`. Names the delivery month of a futures contract. |
| timestamp | An RFC 3339 date-time string with a UTC offset, such as `2026-12-07T15:30:00Z`. The offset is mandatory. |
| symbol | 1 to 10 characters from `A-Z`, `0-9` and `.`, starting with a letter or digit. |

All prices in one document are in one currency. The `currency` member names it and defaults to `USD`.

A JSON document MUST be encoded in UTF-8. The file extension is `.otf.json`. Do not use `.otf` alone, because that extension belongs to OpenType fonts.

## 3. Trade document

A trade document is a JSON object with these members:

| Member | Type | Required | Meaning |
|---|---|---|---|
| `otf` | string | yes | Specification version, `MAJOR.MINOR`. This document defines `1.0`. |
| `underlying` | object | yes | The underlying. See 4.1. |
| `legs` | array | yes | One or more legs. See 4.2. |
| `quantity` | integer ≥ 1 | no | Suggested number of units. See 4.3. |
| `kind` | string | see 4.4 | `trade` or `template`. Default `trade`. |
| `entry` | object | no | Suggested order and entry conditions. See 5.2. |
| `exit` | object | no | Exit plan. See 5.3. |
| `reference` | object | no | Market snapshot the suggestion was priced from. See 5.4. |
| `currency` | string | no | ISO 4217 code. Default `USD`. |
| `id` | string | no | Identifier chosen by the author, 1 to 128 characters. |
| `created` | timestamp | no | When the author created the document. |
| `author` | object | no | `name` (required) and `url`. |
| `strategy` | string | no | Strategy name. Informational. See Appendix A. |
| `thesis` | string | no | Rationale in plain text, at most 4000 characters. |
| `analytics` | object | no | Figures computed by the author. Informational. See 5.5. |

The smallest valid document names an underlying and one option leg:

```json
{
  "otf": "1.0",
  "underlying": { "symbol": "AAPL", "type": "equity" },
  "legs": [
    { "type": "option", "action": "buy", "ratio": 1,
      "expiration": "2027-01-15", "strike": 250, "right": "call" }
  ]
}
```

Some members are **informational**. At the top level these are `id`, `created`, `author`, `strategy`, `thesis` and `analytics`. Within a leg they are `quote` and `occ`, and within the exit plan there is `note`. A receiver MUST NOT use an informational member to decide which instruments to trade. Only the `legs` array decides that.

## 4. Underlying and legs

### 4.1 Underlying

| Member | Type | Required | Meaning |
|---|---|---|---|
| `symbol` | symbol | yes | Ticker of the stock, ETF or index, or the root of the futures product. |
| `type` | string | yes | `equity`, `index` or `future`. |
| `exchange` | string | no | Listing exchange code, such as `CME`. Authors SHOULD include it for futures. |

Use `equity` for both stocks and ETFs. For `future`, the symbol is the product root with no month code. Write `ES`, not `ESH7`. Each leg names its own delivery month.

### 4.2 Legs

Every leg has these members:

| Member | Type | Required | Meaning |
|---|---|---|---|
| `type` | string | yes | `option`, `stock` or `future`. |
| `action` | string | yes | `buy` or `sell`. |
| `ratio` | integer ≥ 1 | yes | Size of this leg within one unit. See 4.3. |
| `quote` | object | no | Market data for this leg at `reference.asOf`. Informational. |

The order of the legs has no meaning.

#### Option legs

| Member | Type | Required | Meaning |
|---|---|---|---|
| `expiration` | date | see text | Expiration date of the option. |
| `expirationBy` | object | see text | A selector that chooses the expiration later. See 4.4. |
| `strike` | decimal > 0 | see text | Strike price. |
| `strikeBy` | object | see text | A selector that chooses the strike later. See 4.4. |
| `right` | string | yes | `call` or `put`. |
| `root` | symbol | no | Option root, also called the trading class. Defaults to the underlying symbol. |
| `multiplier` | decimal > 0 | see text | Contract multiplier. |
| `contract` | month | see text | Delivery month of the underlying futures contract. |
| `occ` | string | no | The 21-character OCC option symbol. Informational. |

Two pairs of members are alternatives. An option leg MUST have exactly one of `expiration` and `expirationBy`, and exactly one of `strike` and `strikeBy`. The first of each pair names a fixed value.

The `multiplier` defaults to 100 for `equity` and `index` underlyings. Futures have no default, so the member is required when the underlying type is `future`.

The `contract` member is also required for `future` underlyings. It MUST NOT appear otherwise.

Authors MUST set `root` when it differs from the underlying symbol. Two cases are common:

- **Index options.** SPX options that settle in the morning use the root `SPX`. Those that settle in the afternoon use `SPXW`. Both can expire on the same date, so the root is the only thing that tells them apart.
- **Adjusted contracts.** After a corporate action, an option may trade under a root such as `XYZ1` and deliver something other than 100 shares. Authors MUST set `root`, and MUST set `multiplier` when it is not 100.

The `occ` member is allowed only for `equity` and `index` underlyings. When present, it MUST match the root, expiration, right and strike of the leg. The symbol is built from four parts:

1. The root, padded with spaces on the right to 6 characters.
2. The expiration as `YYMMDD`.
3. `C` or `P`.
4. The strike multiplied by 1000, padded with zeros on the left to 8 digits.

For example, the SPY call expiring 2027-01-15 with strike 612.5 is `SPY   270115C00612500`.

#### Stock legs

A stock leg has no further members. It trades shares of the underlying. Its `ratio` is a number of shares, and its multiplier is always 1. A covered call is therefore `buy 100` shares and `sell 1` call.

Stock legs are allowed only when the underlying type is `equity`.

#### Future legs

| Member | Type | Required | Meaning |
|---|---|---|---|
| `contract` | month | yes | Delivery month of the futures contract. |
| `multiplier` | decimal > 0 | yes | Contract multiplier. |

Future legs are allowed only when the underlying type is `future`.

#### Leg quotes

A `quote` object holds any of `bid`, `ask`, `mark`, `last`, `iv`, `delta`, `gamma`, `theta` and `vega`. Prices are per share or per point, not per contract. The `iv` value is a decimal fraction, so `0.25` means 25%. Greeks are for one long contract, per share.

### 4.3 Units, ratios and quantity

One **unit** is one set of legs at their ratios. The `quantity` member is the suggested number of units, so the total size of a leg is `quantity × ratio`.

Ratios MUST be in lowest terms. That is, the ratios of a trade have no common divisor greater than 1. To suggest two iron condors, write ratios of 1 and a `quantity` of 2. Every trade then has exactly one representation.

The `quantity` member is optional. When it is absent, the author makes no size suggestion, and the receiver or the user chooses the size.

### 4.4 Templates and selectors

Sometimes an author does not want to fix the contracts. "Sell the 16 delta put about 45 days out" names a rule, and the right contract depends on the day the trade is placed. A **selector** expresses such a rule. A document that contains any selector is a **template**.

A template MUST set `kind` to `template`. A document with no selectors is a fixed trade. It MAY set `kind` to `trade`, which is also the default.

#### Expiration selector

The `expirationBy` object has one member:

| Member | Type | Meaning |
|---|---|---|
| `dte` | integer ≥ 0 | Target number of calendar days to expiration. |

#### Strike selectors

The `strikeBy` object takes one of two shapes.

A **delta selector** has one member:

| Member | Type | Meaning |
|---|---|---|
| `delta` | decimal, above 0 and below 1 | Target delta as a fraction, without a sign. Write `0.16` for both a 16 delta call and a 16 delta put. |

An **offset selector** has two members:

| Member | Type | Meaning |
|---|---|---|
| `leg` | integer ≥ 1 | The number of the leg to start from. The first leg in `legs` is 1. |
| `offset` | decimal | Price points to add to that leg's strike. It can be negative or zero. |

The leg that an offset starts from MUST be a different leg, and MUST be an option. It can itself use a selector, but offsets MUST NOT form a loop.

This template sells the put nearest 16 delta about 45 days out, and buys the put 5 points below it:

```json
{
  "otf": "1.0",
  "kind": "template",
  "underlying": { "symbol": "SPY", "type": "equity" },
  "legs": [
    { "type": "option", "action": "sell", "ratio": 1, "right": "put",
      "expirationBy": { "dte": 45 }, "strikeBy": { "delta": 0.16 } },
    { "type": "option", "action": "buy", "ratio": 1, "right": "put",
      "expirationBy": { "dte": 45 }, "strikeBy": { "leg": 1, "offset": -5 } }
  ]
}
```

A leg can mix fixed values and selectors. For example, it can name a fixed expiration and choose the strike by delta.

A leg with a selector MUST NOT have `occ` or `quote`, because those describe one known contract.

#### Resolving a template

A receiver **resolves** a template into a fixed trade before it does anything else with it. It MUST take these steps in order:

1. **Expirations.** For each `expirationBy`, look at the expirations listed for the leg's root. Choose the one whose number of calendar days from today is nearest `dte`. If two are equally near, choose the later one.
2. **Delta strikes.** For each delta selector, look at the strikes listed for the leg's expiration, root and right. Choose the strike whose delta, ignoring its sign, is nearest the target. If two are equally near, choose the one further out of the money.
3. **Offset strikes.** For each offset selector, take the resolved strike of the leg named by `leg` and add `offset`. That named leg is resolved first. The result MUST be a listed strike for the expiration of the leg being resolved. If it is not listed, stop and tell the user. Do not move to a nearby strike.
4. **Replace.** Replace every selector with the `expiration` or `strike` it resolved to, and set `kind` to `trade`.

"Today" is the current date at the listing exchange. For futures options, step 1 considers only options on the contract named by the leg's `contract` member.

The result is an ordinary fixed trade, and it MUST pass the validation in section 6. One failure is worth naming: two legs can resolve to the same contract, which rule V6 forbids. After that, the receiver carries on with the steps in section 8.

Results can differ. Delta depends on the pricing model, on the volatility input and on the moment of the quote, so two receivers can resolve the same template to different contracts. An author who needs every receiver to trade the same contracts MUST publish a fixed trade.

## 5. Prices, entry and exit

### 5.1 Net price

Every trade-level price in OTF is a **net price** for one unit. The net price is never negative. A separate **effect** says who pays:

- `debit`: the user pays the net price.
- `credit`: the user receives the net price.
- `even`: the net price is zero.

The net price is quoted the same way brokers quote a spread: per share, in option price points. To compute it from leg prices:

1. For each leg, compute `ratio × price × multiplier`. The multiplier of a stock leg is 1.
2. Add the results for the bought legs and subtract the results for the sold legs. The sum is the cash for one unit. A positive sum is a debit and a negative sum is a credit.
3. Divide the absolute value by the multiplier of the option legs.

All option legs in a trade MUST have the same multiplier, so step 3 is always well defined.

Examples:

| Trade | Leg prices | Net price |
|---|---|---|
| Buy 1 call, sell 1 call | 9.80 and 5.60 | 4.20 debit |
| Sell 1 call spread and 1 put spread | 1.63, 0.94, 1.53, 0.97 | 1.25 credit |
| Buy 100 shares, sell 1 call | 484.90 and 6.50 | 478.40 debit |
| Sell 1 call, buy 2 calls | 9.00 and 4.50 | even |

The cash for `quantity` units is `net price × option multiplier × quantity`.

### 5.2 Entry

The `entry` object suggests how to open the trade.

| Member | Type | Required | Meaning |
|---|---|---|---|
| `type` | string | yes | `limit` or `market`. |
| `price` | decimal ≥ 0 | for `limit` | Suggested net limit price. |
| `effect` | string | for `limit` | `debit`, `credit` or `even`. |
| `worstPrice` | decimal ≥ 0 | no | The least favorable net price the author still endorses. |
| `tif` | string | no | Time in force: `day` or `gtc` (good till cancelled). |
| `validUntil` | timestamp | no | Do not open the trade after this time. |
| `underlyingMin` | decimal > 0 | no | Do not open the trade while the underlying is below this price. |
| `underlyingMax` | decimal > 0 | no | Do not open the trade while the underlying is above this price. |

Rules for these members:

- A `market` entry MUST NOT have `price`, `effect` or `worstPrice`.
- The `price` is 0 exactly when the `effect` is `even`.
- The `worstPrice` has the same effect as `price`. For a debit it MUST be at least `price`. For a credit it MUST be at most `price`. It MUST NOT appear when the effect is `even`.

When `entry` is absent, the author suggests the structure only. The receiver prices the trade from live quotes.

In a template the contracts are not yet known, so the author cannot know the market price. A limit `price` in a template is a threshold. For a credit it is the least the trade should pay, and for a debit it is the most the trade should cost.

### 5.3 Exit

The `exit` object describes when to close the position. Each member is an independent condition. The plan is to close the whole position when the first condition is met.

| Member | Type | Meaning |
|---|---|---|
| `profitTarget` | target | Close when the profit reaches this level. |
| `stopLoss` | target | Close when the loss reaches this level. |
| `underlyingAbove` | decimal > 0 | Close when the underlying trades at or above this price. |
| `underlyingBelow` | decimal > 0 | Close when the underlying trades at or below this price. |
| `byDate` | date | Close before the end of trading on this date. |
| `dte` | integer ≥ 0 | Close when this many calendar days or fewer remain before the earliest option expiration. |
| `note` | string | Plain text for the user, at most 1000 characters. Informational. |

An `exit` object MUST have at least one member.

A **target** is an object with exactly one member:

- `percent`: a percentage of the net price at which the trade was actually opened.
- `amount`: an amount in net price points.

Both measure profit or loss for one unit, in net price points. The profit is the cash received over the life of the trade minus the cash paid, divided by the option multiplier.

Examples:

| Entry | Target | The condition is met when |
|---|---|---|
| 1.25 credit | `profitTarget` of 50 percent | The position can be closed for a 0.625 debit or less. |
| 1.25 credit | `stopLoss` of 200 percent | Closing the position costs a 3.75 debit or more. |
| 4.20 debit | `profitTarget` of 100 percent | The position can be closed for an 8.40 credit or more. |
| 4.20 debit | `stopLoss` with an amount of 2 | The position can only be closed for a 2.20 credit or less. |

A `percent` target is undefined when the entry price is zero. A document whose entry effect is `even` MUST use `amount`.

### 5.4 Reference snapshot

The `reference` object records the market at the time the author priced the trade.

| Member | Type | Required | Meaning |
|---|---|---|---|
| `asOf` | timestamp | yes | Time of the snapshot. Leg quotes are from this time too. |
| `underlyingPrice` | decimal > 0 | no | Price of the underlying at that time. |

A receiver can compare the snapshot with live quotes to show the user how far the market has moved.

### 5.5 Analytics

The `analytics` object holds figures the author computed for one unit at the suggested entry price. All members are optional, but the object MUST have at least one.

| Member | Type | Meaning |
|---|---|---|
| `maxProfit` | decimal ≥ 0 or `"unlimited"` | Largest possible profit, in currency. |
| `maxLoss` | decimal ≥ 0 or `"unlimited"` | Largest possible loss, in currency. |
| `breakevens` | array of decimal | Underlying prices at which the trade breaks even at expiration. |
| `pop` | decimal 0 to 1 | Estimated probability of profit. |
| `delta`, `gamma`, `theta`, `vega` | decimal | Position greeks for one unit, including the multiplier. |

Receivers SHOULD compute these figures again from live data and SHOULD NOT present the author's figures as current.

### 5.6 Underlying price levels for futures

Several members hold a price level of the underlying: `underlyingMin`, `underlyingMax`, `underlyingAbove`, `underlyingBelow` and `underlyingPrice`. When the underlying type is `future`, these refer to the futures contract with the earliest delivery month among the legs.

## 6. Validation

A document is valid when it satisfies the JSON Schema and every rule below. The rule identifiers are stable, and tools SHOULD report them.

| Rule | Requirement |
|---|---|
| V1 | The major version in `otf` is 1. |
| V2 | At least one leg is an option. |
| V3 | Stock legs appear only with an `equity` underlying. Future legs appear only with a `future` underlying. |
| V4 | With a `future` underlying, every option leg has `contract` and `multiplier` and has no `occ`. With any other underlying, no option leg has `contract`. |
| V5 | Every date is a real calendar date. |
| V6 | No two legs name the same instrument. |
| V7 | The leg ratios have no common divisor greater than 1. |
| V8 | All option legs have the same multiplier. |
| V9 | An `occ` symbol matches its leg, as described in 4.2. |
| V10 | The entry `price` is 0 exactly when the `effect` is `even`. |
| V11 | The `worstPrice` is not more favorable than `price`, and is absent when the effect is `even`. |
| V12 | `underlyingMin` is not greater than `underlyingMax`. |
| V13 | `validUntil` is later than `created` and later than `reference.asOf`. |
| V14 | `exit.byDate` is not after the last option expiration. `underlyingBelow` is less than `underlyingAbove`. No target uses `percent` when the entry effect is `even`. |
| V15 | `kind` is `template` when any leg has a selector, and is absent or `trade` when none does. |
| V16 | A leg with a selector has no `occ` and no `quote`. An offset selector names an existing option leg other than itself, and offsets do not form a loop. |

Two option legs name the same instrument when they agree on root, contract, expiration, strike and right. Legs with selectors are compared on their selectors, so two legs with the same root, right and selectors also break rule V6.

In a template, some rules cannot be checked until the template is resolved. Rule V5 skips an expiration that is not fixed. Rule V14 skips the `byDate` check unless every expiration is fixed.

An author MUST NOT publish an invalid document. A receiver MUST reject an invalid document and SHOULD tell the user which rule failed.

Validity does not mean the instruments exist. A valid document can name an expiration or strike that is not listed. Section 8 covers that check.

## 7. Compact form

The compact form is one line of text. It carries the **core** of a trade: the underlying, quantity, legs, entry, exit plan, reference snapshot and currency. It does not carry the informational members listed in section 3, or extension members.

Converting a compact string to JSON and back gives the same string, once the string is in canonical form. Converting JSON to compact drops the informational members and nothing else.

### 7.1 Example

```
OTF1 SPY x2 -1 2027-01-15 610C +1 2027-01-15 615C -1 2027-01-15 590P +1 2027-01-15 585P @1.25cr tif=day tp=50% sl=200%
```

This line means: two iron condors on SPY for a net credit of 1.25, as a day order. Take profit at 50% of the credit and stop out at a loss of 200% of the credit.

A template looks like this:

```
OTF1 SPY -1 45dte 0.16dP +1 45dte L1-5P @0.8cr tp=50% sl=200% dte=21
```

This line means: on SPY, about 45 days out, sell the put nearest 16 delta and buy the put 5 points below it, for a credit of at least 0.80. Take profit at 50%, stop out at a loss of 200%, and close when 21 days remain.

### 7.2 Grammar

Tokens are separated by one or more spaces. The grammar uses ABNF (RFC 5234).

```abnf
trade       = "OTF1" SP underlying [SP quantity] 1*(SP leg) [SP price] *(SP attr)

underlying  = [type-mark] symbol ["@" exchange]
type-mark   = "^" / "/"                ; "^" index, "/" future, none equity
quantity    = "x" pos-int

leg         = side pos-int SP instrument *(SP leg-attr)
side        = "+" / "-"                ; "+" buy, "-" sell
instrument  = option / "STK" / future
option      = expiry SP strike right / occ-symbol
expiry      = date / 1*DIGIT "dte"     ; fixed date, or days to expiration
strike      = number                   ; fixed strike
            / number "d"               ; delta, as a fraction
            / "L" pos-int ("+" / "-") number   ; offset from a leg
right       = "C" / "P"
occ-symbol  = 1*6(ALPHA / DIGIT) 6DIGIT right 8DIGIT
future      = "FUT" SP month
leg-attr    = "root=" symbol / "fut=" month / "mult=" number

price       = "@" number effect / "@even" / "@mkt"
effect      = "db" / "cr"

attr        = "worst=" number / "tif=" ("day" / "gtc")
            / "until=" timestamp / "undmin=" number / "undmax=" number
            / "tp=" target / "sl=" target
            / "above=" number / "below=" number
            / "by=" date / "dte=" 1*DIGIT
            / "ref=" number / "asof=" timestamp
            / "ccy=" 3ALPHA
target      = number ["%"]

number      = 1*DIGIT ["." 1*DIGIT]
pos-int     = %x31-39 *DIGIT
date        = 4DIGIT "-" 2DIGIT "-" 2DIGIT
month       = 4DIGIT "-" 2DIGIT
symbol      = (ALPHA / DIGIT) *9(ALPHA / DIGIT / ".")
exchange    = ALPHA *9(ALPHA / DIGIT)
timestamp   = <RFC 3339 date-time with offset>
```

### 7.3 Mapping to JSON

| Compact | JSON |
|---|---|
| `OTF1` | `"otf": "1.0"` |
| `SPY`, `^SPX`, `/ES` | `underlying.symbol` with `type` of `equity`, `index` or `future` |
| `/ES@CME` | `underlying.exchange` |
| `x2` | `quantity` |
| `+1`, `-2` | A leg with `action` of `buy` or `sell`, and its `ratio` |
| `2027-01-15 610C` | An option leg: `expiration`, `strike`, `right` |
| `SPY270115C00610000` | The same option leg, written as an OCC symbol. See 7.5. |
| `45dte` in place of the date | `expirationBy` with a `dte` of 45 |
| `0.16dP` | `strikeBy` with a `delta` of 0.16, and a `right` of `put` |
| `L1-5P`, `L3+15C` | `strikeBy` with the `leg` and the `offset`, and the `right` |
| `STK` | A stock leg |
| `FUT 2027-03` | A future leg and its `contract` |
| `root=`, `fut=`, `mult=` | `root`, `contract` and `multiplier` of the leg they follow |
| `@1.25db`, `@1.25cr` | `entry` with `type` of `limit`, the `price` and the `effect` |
| `@even` | `entry` with `type` of `limit`, a `price` of 0 and an `effect` of `even` |
| `@mkt` | `entry` with `type` of `market` |
| `worst=`, `tif=`, `until=`, `undmin=`, `undmax=` | `entry.worstPrice`, `tif`, `validUntil`, `underlyingMin`, `underlyingMax` |
| `tp=50%`, `tp=0.6` | `exit.profitTarget` with `percent` or `amount` |
| `sl=200%`, `sl=2.5` | `exit.stopLoss` with `percent` or `amount` |
| `above=`, `below=`, `by=`, `dte=` | `exit.underlyingAbove`, `underlyingBelow`, `byDate`, `dte` |
| `ref=`, `asof=` | `reference.underlyingPrice`, `reference.asOf` |
| `ccy=` | `currency` |

Further rules:

- The compact form has no token for `kind`. A parser sets `kind` to `template` when any leg uses a selector, and leaves it out otherwise.
- A delta is a fraction above 0 and below 1. A parser MUST reject `16dP` and SHOULD suggest `0.16dP`.
- The attributes `worst`, `tif`, `until`, `undmin` and `undmax` require a price token.
- The `ref` attribute requires `asof`.
- An attribute MUST NOT appear twice.
- A leg attribute MUST directly follow its leg.
- After parsing, the resulting document MUST pass the validation in section 6.

### 7.4 Reading and writing

A parser MUST accept letters in either case, and MUST accept the attributes after the price in any order.

A writer MUST produce the canonical form:

- `OTF1`, symbols, `STK`, `FUT`, `C`, `P`, the `L` of an offset and the `T` and `Z` of timestamps in uppercase. Attribute names, `x`, `dte`, the `d` of a delta, `db`, `cr`, `even`, `mkt`, `day` and `gtc` in lowercase.
- An offset with its sign, and `+0` for an offset of zero.
- One space between tokens, with no space at the start or end.
- Legs in the order of the `legs` array.
- Option legs as a date and a strike, such as `2027-01-15 610C`. A writer MUST NOT write OCC symbols.
- Leg attributes in the order `root`, `fut`, `mult`. Only attributes present in the JSON document are written.
- Trade attributes in the order they appear in the `attr` rule of the grammar.
- Numbers with no trailing zeros after the decimal point, and no decimal point for whole numbers. Write `4.2` and `610`, not `4.20` and `610.0`.

### 7.5 OCC symbols as legs

People often copy an option symbol straight from a broker platform. A parser MUST therefore accept an OCC symbol in place of the date and strike of an option leg. These two legs are the same:

```
-1 2027-01-15 610C
-1 SPY270115C00610000
```

The symbol is written with its padding spaces removed, because spaces separate tokens. It has four parts, as described in 4.2:

1. The root, 1 to 6 letters or digits.
2. The expiration as `YYMMDD`. The year is in the range 2000 to 2099.
3. `C` or `P`.
4. The strike multiplied by 1000, as 8 digits.

The parser converts the symbol to `expiration`, `strike` and `right`. It sets `root` only when the root in the symbol differs from the underlying symbol. It does not set the `occ` member.

Further rules:

- The underlying still comes first. `OTF1 SPY +1 SPY270115C00610000` is correct.
- An OCC symbol MUST NOT be used when the underlying type is `future`.
- The `root` attribute MUST NOT follow an OCC symbol. The `mult` attribute MAY follow it.

Some stock tickers contain a dot, but option roots never do. For example, options on `BRK.B` use the root `BRKB`. The parser handles this through the rule above, because the root differs from the underlying symbol and so is kept.

## 8. Receiver behavior

A trade document is a suggestion. It becomes an order only when the user confirms it.

A receiver that imports a trade MUST take these steps in order:

1. **Validate.** Check the document against section 6. Reject it if it is invalid.
2. **Resolve selectors.** If the document is a template, turn it into a fixed trade as described in 4.4, and validate the result.
3. **Find the contracts.** Find every leg in the broker's instrument list. Match options on root, expiration, strike and right, plus the contract month for futures options. If any leg cannot be found, stop and tell the user. Do not replace it with a nearby strike or date.
4. **Check the multiplier.** Compare each resolved contract's multiplier with the document. If they differ, stop and tell the user. The contract has probably been adjusted since the author wrote the trade.
5. **Reprice.** Fetch live quotes for every leg and for the underlying. Compute the current net price with the method in 5.1.
6. **Check the entry conditions.** Compare the current time with `validUntil`, and the underlying price with `underlyingMin` and `underlyingMax`. If a condition fails, warn the user before going further.
7. **Present.** Show the user the legs, the suggested price, the current net price and any warnings. For a template, show the contracts it resolved to.
8. **Confirm.** Send the order only after the user approves it.

A receiver MUST NOT send an order without the user's approval. A user may give an automated system standing approval. That decision belongs to the user, and the document cannot grant it.

The receiver MAY move the limit price away from `entry.price` to follow the market. When `worstPrice` is present, the receiver SHOULD warn the user before sending a limit that is less favorable than `worstPrice`.

When `quantity` is absent, the receiver MUST get the size from the user or from the user's own sizing rules.

When `tif` is absent, the receiver SHOULD use `day`.

When `validUntil` is absent and `reference.asOf` falls in an earlier trading session, the receiver SHOULD tell the user that the suggestion is from an earlier session.

## 9. Versioning and extensions

The `otf` member holds `MAJOR.MINOR`.

- A new **minor** version only adds optional members or new values that older receivers can safely ignore.
- A new **major** version can change or remove anything.

When the rule applies to a receiver built for version 1.x:

- If the major version is not 1, the receiver MUST reject the document.
- If the minor version is higher than the receiver knows, the receiver MUST ignore members it does not recognize and process the rest.
- If the minor version is one the receiver knows, the receiver MUST reject unknown members, apart from extension members.

Any object in a document MAY contain **extension members**. Their names start with `x-`, as in `x-acme-score`. A receiver MUST ignore the ones it does not understand. An extension can add information, but it MUST NOT change the meaning of a member defined in this specification.

The compact form has a major version only. A string that starts with `OTF1` follows the grammar of the latest 1.x specification, whatever its minor version.

## 10. Security considerations

A trade document comes from another party and can cause financial loss if handled carelessly.

- **No automatic execution.** Section 8 requires the user's approval. A document cannot waive it.
- **Untrusted text.** The `thesis`, `note`, `author` and extension members are plain text from the author. A receiver MUST escape them before display, and MUST NOT render them as HTML or follow instructions they contain.
- **Stale or misleading prices.** The suggested price, leg quotes and analytics may be old, wrong or chosen to mislead. A receiver MUST price the trade from its own live data before showing an order to the user.
- **Unlimited risk.** A trade can carry unlimited loss whatever `analytics.maxLoss` says. A receiver SHOULD compute the risk itself and show it to the user.
- **No proof of origin.** The `author` member is a claim and is not verified. Systems that need to know who wrote a document SHOULD sign it by a separate means, such as a detached signature over the file.
- **Size limits.** A receiver SHOULD reject documents that are far larger than a real trade needs. A limit of 64 KB is reasonable.

## Appendix A: Strategy names

The `strategy` member is a label for people. It is lowercase words joined by hyphens. Authors SHOULD use a name from this list when one fits:

| Legs | Names |
|---|---|
| One | `long-call`, `long-put`, `short-call`, `short-put` |
| Two, same expiration | `bull-call-spread`, `bear-call-spread`, `bull-put-spread`, `bear-put-spread`, `long-straddle`, `short-straddle`, `long-strangle`, `short-strangle`, `risk-reversal`, `call-ratio-spread`, `put-ratio-spread`, `call-ratio-backspread`, `put-ratio-backspread` |
| Two, different expirations | `calendar-spread`, `diagonal-spread` |
| With shares or futures | `covered-call`, `protective-put`, `collar` |
| Three or four | `butterfly`, `broken-wing-butterfly`, `iron-butterfly`, `condor`, `iron-condor`, `double-calendar`, `double-diagonal`, `box-spread` |
| Anything else | `custom` |

A receiver MUST NOT rely on this name. If it shows a strategy name, it SHOULD work the name out from the legs.

## Appendix B: Examples

The `examples` directory holds each trade in both forms. The `.otf.json` file is the JSON form and the `.otf.txt` file is its compact form.

| File | Shows |
|---|---|
| `long-call` | The smallest valid document. |
| `bull-call-spread` | A two-leg debit spread with a quantity. |
| `iron-condor` | Every member: entry conditions, exit plan, snapshot, leg quotes, analytics. |
| `qqq-iron-condor` | The trade shown in the README, with an extension member in `analytics`. |
| `calendar-spread` | Legs with different expirations and an exit date. |
| `covered-call` | A stock leg with a ratio of 100 shares. |
| `call-ratio-backspread` | Unequal ratios and an entry at even. |
| `spx-put-credit-spread` | An index underlying with the `SPXW` root and OCC symbols. |
| `es-short-strangle` | Options on futures with a contract month and multiplier. |
| `es-covered-call` | A future leg and a market entry. |
| `template-put-credit-spread` | A template: days to expiration, a delta strike and an offset strike. |
| `template-iron-condor` | A template with a fixed expiration, two delta strikes and two offset wings. |
