import copy
import json
from pathlib import Path

import pytest

from otf import CompactError, core, from_compact, to_compact, validate
from otf.__main__ import main
from otf.validate import occ_symbol

EXAMPLES = sorted((Path(__file__).resolve().parent.parent / "examples").glob("*.otf.json"))


def load(name: str) -> dict:
    return json.loads(next(p for p in EXAMPLES if p.name == f"{name}.otf.json").read_text())


def rules(doc) -> set:
    return {issue.rule for issue in validate(doc)}


def option(action="buy", strike=100, right="call", expiration="2027-01-15", ratio=1, **extra):
    return {"type": "option", "action": action, "ratio": ratio,
            "expiration": expiration, "strike": strike, "right": right, **extra}


def trade(*legs, utype="equity", **extra):
    return {"otf": "1.0", "underlying": {"symbol": "XYZ", "type": utype}, "legs": list(legs), **extra}


# ---- examples ------------------------------------------------------------

def test_examples_exist():
    assert len(EXAMPLES) >= 9


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_example_is_valid(path):
    assert validate(json.loads(path.read_text())) == []


@pytest.mark.parametrize("path", EXAMPLES, ids=lambda p: p.name)
def test_example_compact_round_trip(path):
    doc = json.loads(path.read_text())
    compact = path.with_suffix(".txt").read_text().strip()
    assert to_compact(doc) == compact
    parsed = from_compact(compact)
    assert parsed == core(doc)
    assert validate(parsed) == []
    assert to_compact(parsed) == compact


# ---- structural rules ----------------------------------------------------

@pytest.mark.parametrize("mutate", [
    lambda d: d.pop("otf"),
    lambda d: d.pop("legs"),
    lambda d: d.update(legs=[]),
    lambda d: d.update(unknown=1),
    lambda d: d["legs"][0].update(ratio=0),
    lambda d: d["legs"][0].update(strike=-5),
    lambda d: d["legs"][0].update(right="CALL"),
    lambda d: d["legs"][0].update(expiration="15 JAN 27"),
    lambda d: d["legs"][0].update(type="warrant"),
    lambda d: d["legs"][0].update(bogus=True),
    lambda d: d.update(entry={"type": "limit"}),
    lambda d: d.update(entry={"type": "limit", "price": -1, "effect": "credit"}),
    lambda d: d.update(entry={"type": "market", "price": 1, "effect": "debit"}),
    lambda d: d.update(exit={}),
    lambda d: d.update(exit={"profitTarget": {"percent": 50, "amount": 1}}),
    lambda d: d.update(exit={"profitTarget": {}}),
    lambda d: d.update(created="2026-12-07 15:30"),
    lambda d: d.update(reference={"underlyingPrice": 100}),
    lambda d: d.update(analytics={"maxLoss": "infinite"}),
])
def test_schema_violations(mutate):
    doc = trade(option())
    mutate(doc)
    assert rules(doc) == {"schema"}


def test_extension_members_are_allowed():
    doc = trade(option(**{"x-note": 1}), **{"x-vendor": {"anything": True}})
    assert validate(doc) == []


def test_unsupported_major_version():
    assert rules(trade(option(), otf="2.0")) == {"V1"}


def test_newer_minor_version_ignores_unknown_members():
    doc = trade(option(newLegMember=1), otf="1.7", newTopMember="x")
    assert validate(doc) == []
    doc["legs"][0]["ratio"] = 0
    assert rules(doc) == {"schema"}


# ---- semantic rules ------------------------------------------------------

def test_v2_needs_an_option_leg():
    assert rules(trade({"type": "stock", "action": "buy", "ratio": 1})) == {"V2"}


def test_v3_leg_types_follow_underlying_type():
    stock = {"type": "stock", "action": "buy", "ratio": 100}
    future = {"type": "future", "action": "buy", "ratio": 1, "contract": "2027-03", "multiplier": 50}
    assert rules(trade(stock, option(), utype="index")) == {"V3"}
    assert rules(trade(future, option())) == {"V3"}


def test_v4_futures_options():
    assert rules(trade(option(), utype="future")) == {"V4"}
    assert rules(trade(option(contract="2027-03"))) == {"V4"}
    assert validate(trade(option(contract="2027-03", multiplier=50), utype="future")) == []


def test_v5_real_calendar_dates():
    assert rules(trade(option(expiration="2027-02-30"))) == {"V5"}


def test_v6_duplicate_instruments():
    assert rules(trade(option("buy"), option("sell"))) == {"V6"}
    assert validate(trade(option("buy"), option("sell", root="XYZ1"))) == []


def test_v7_ratios_in_lowest_terms():
    assert rules(trade(option(ratio=2), option("sell", strike=110, ratio=4))) == {"V7"}
    assert rules(trade(option(ratio=2))) == {"V7"}


def test_v8_one_option_multiplier():
    assert rules(trade(option(), option("sell", strike=110, multiplier=10))) == {"V8"}


def test_v9_occ_symbol_matches_leg():
    assert occ_symbol("SPY", "2027-01-15", "call", 612.5) == "SPY   270115C00612500"
    assert rules(trade(option(occ="XYZ   270115C00100000"))) == set()
    assert rules(trade(option(occ="XYZ   270115P00100000"))) == {"V9"}


def test_v10_even_means_zero():
    assert rules(trade(option(), entry={"type": "limit", "price": 0, "effect": "debit"})) == {"V10"}
    assert rules(trade(option(), entry={"type": "limit", "price": 1, "effect": "even"})) == {"V10"}


def test_v11_worst_price_direction():
    debit = {"type": "limit", "price": 2, "effect": "debit", "worstPrice": 1.9}
    credit = {"type": "limit", "price": 2, "effect": "credit", "worstPrice": 2.1}
    assert rules(trade(option(), entry=debit)) == {"V11"}
    assert rules(trade(option(), entry=credit)) == {"V11"}
    assert validate(trade(option(), entry={**debit, "worstPrice": 2.1})) == []
    assert validate(trade(option(), entry={**credit, "worstPrice": 1.9})) == []


def test_v12_underlying_range():
    entry = {"type": "market", "underlyingMin": 110, "underlyingMax": 100}
    assert rules(trade(option(), entry=entry)) == {"V12"}


def test_v13_valid_until_after_snapshot():
    doc = trade(option(), created="2026-12-07T15:00:00Z",
                entry={"type": "market", "validUntil": "2026-12-07T10:00:00-05:00"})
    assert rules(doc) == {"V13"}
    doc["entry"]["validUntil"] = "2026-12-07T10:00:01-05:00"
    assert validate(doc) == []


def test_v14_exit_inside_option_life():
    assert rules(trade(option(), exit={"byDate": "2027-01-16"})) == {"V14"}
    assert validate(trade(option(), exit={"byDate": "2027-01-15"})) == []
    assert rules(trade(option(), exit={"underlyingAbove": 90, "underlyingBelow": 95})) == {"V14"}
    even = {"type": "limit", "price": 0, "effect": "even"}
    assert rules(trade(option(), entry=even, exit={"stopLoss": {"percent": 50}})) == {"V14"}
    assert validate(trade(option(), entry=even, exit={"stopLoss": {"amount": 1}})) == []


# ---- templates and selectors --------------------------------------------

def selector_leg(action="sell", right="put", dte=45, expiration=None, **strike_by):
    leg = {"type": "option", "action": action, "ratio": 1, "right": right, "strikeBy": strike_by}
    if expiration:
        leg["expiration"] = expiration
    else:
        leg["expirationBy"] = {"dte": dte}
    return leg


def template(*legs, **extra):
    return trade(*legs, kind="template", **extra)


def test_template_with_delta_offset_and_dte_is_valid():
    doc = template(selector_leg(delta=0.16), selector_leg("buy", leg=1, offset=-5))
    assert validate(doc) == []
    fixed_strike = option("buy", 90, "put")
    del fixed_strike["expiration"]
    fixed_strike["expirationBy"] = {"dte": 0}
    mixed = template(selector_leg(delta=0.3, expiration="2027-01-15"), fixed_strike)
    assert validate(mixed) == []


@pytest.mark.parametrize("mutate", [
    lambda leg: leg.update(strike=100),
    lambda leg: leg.pop("strikeBy"),
    lambda leg: leg.update(expiration="2027-01-15"),
    lambda leg: leg.pop("expirationBy"),
    lambda leg: leg.update(strikeBy={"delta": 0}),
    lambda leg: leg.update(strikeBy={"delta": 1}),
    lambda leg: leg.update(strikeBy={"delta": 16}),
    lambda leg: leg.update(strikeBy={"delta": 0.16, "leg": 1, "offset": -5}),
    lambda leg: leg.update(strikeBy={"leg": 1}),
    lambda leg: leg.update(strikeBy={"leg": 0, "offset": 5}),
    lambda leg: leg.update(strikeBy={}),
    lambda leg: leg.update(expirationBy={"dte": -1}),
    lambda leg: leg.update(expirationBy={"dte": 45.5}),
    lambda leg: leg.update(expirationBy={"days": 45}),
])
def test_selector_schema_violations(mutate):
    doc = template(selector_leg(delta=0.16))
    mutate(doc["legs"][0])
    assert rules(doc) == {"schema"}


def test_unknown_kind_is_a_schema_violation():
    assert rules(trade(option(), kind="idea")) == {"schema"}


def test_v15_kind_matches_selectors():
    assert rules(trade(selector_leg(delta=0.16))) == {"V15"}
    assert rules(trade(selector_leg(delta=0.16), kind="trade")) == {"V15"}
    assert rules(trade(option(), kind="template")) == {"V15"}
    assert validate(trade(option(), kind="trade")) == []


def test_v16_selector_legs_have_no_instrument_data():
    for member, value in (("occ", "XYZ   270115P00100000"), ("quote", {"bid": 1})):
        leg = selector_leg(delta=0.16, expiration="2027-01-15")
        leg[member] = value
        assert rules(template(leg)) == {"V16"}


def test_v16_offset_references():
    short = selector_leg(delta=0.16)
    stock = {"type": "stock", "action": "buy", "ratio": 100}
    assert rules(template(short, selector_leg("buy", leg=3, offset=-5))) == {"V16"}
    assert rules(template(short, selector_leg("buy", leg=2, offset=-5))) == {"V16"}
    assert rules(template(stock, selector_leg("sell", "call", leg=1, offset=5))) == {"V16"}
    loop = template(selector_leg(leg=2, offset=5), selector_leg("buy", leg=1, offset=-5))
    assert rules(loop) == {"V16"}
    chain = template(short, selector_leg("buy", leg=1, offset=-5), selector_leg("buy", leg=2, offset=-5))
    assert validate(chain) == []
    assert validate(template(option("sell", 100, "put"), selector_leg("buy", leg=1, offset=-5))) == []


def test_v6_identical_selectors_are_duplicates():
    assert rules(template(selector_leg(delta=0.16), selector_leg("buy", delta=0.16))) == {"V6"}
    assert validate(template(selector_leg(delta=0.16), selector_leg("buy", delta=0.1))) == []
    assert validate(template(selector_leg(delta=0.16), selector_leg("sell", "call", delta=0.16))) == []


def test_v14_exit_date_is_not_checked_against_unresolved_expirations():
    doc = template(selector_leg(delta=0.16), exit={"byDate": "2030-01-01"})
    assert validate(doc) == []


# ---- compact form --------------------------------------------------------

def test_compact_selectors():
    doc = from_compact("otf1 spy -1 45DTE 0.16DP +1 45dte l1-5p -1 2027-01-15 0.3dc +1 2027-01-15 L3+0C mult=100")
    assert doc["kind"] == "template"
    assert [leg.get("expirationBy") for leg in doc["legs"]] == [{"dte": 45}, {"dte": 45}, None, None]
    assert [leg["strikeBy"] for leg in doc["legs"]] == [
        {"delta": 0.16}, {"leg": 1, "offset": -5}, {"delta": 0.3}, {"leg": 3, "offset": 0}]
    assert to_compact(doc) == (
        "OTF1 SPY -1 45dte 0.16dP +1 45dte L1-5P -1 2027-01-15 0.3dC +1 2027-01-15 L3+0C mult=100")


def test_compact_fixed_trades_have_no_kind():
    assert "kind" not in from_compact("OTF1 SPY +1 2027-01-15 600C")
    assert core(trade(option(), kind="trade")) == core(trade(option()))



def test_compact_is_case_insensitive_and_whitespace_tolerant():
    canonical = "OTF1 SPY -1 2027-01-22 610P root=SPYX +1 2027-01-22 600P root=SPYX @1.5cr tif=gtc"
    loose = "  otf1  spy -1 2027-01-22 610p ROOT=spyx +1 2027-01-22 600P Root=SPYX  @1.5CR TIF=GTC "
    assert to_compact(from_compact(loose)) == canonical


def test_compact_attribute_order_is_free_but_output_is_canonical():
    text = "OTF1 SPY +1 2027-01-15 600C @2db dte=7 tp=50% tif=day"
    assert to_compact(from_compact(text)) == "OTF1 SPY +1 2027-01-15 600C @2db tif=day tp=50% dte=7"


def test_compact_numbers_are_canonical():
    doc = from_compact("OTF1 SPY +1 2027-01-15 600.50C @2.10db")
    assert doc["legs"][0]["strike"] == 600.5
    assert to_compact(doc) == "OTF1 SPY +1 2027-01-15 600.5C @2.1db"


def test_compact_accepts_occ_symbols():
    doc = from_compact("OTF1 SPY -1 SPY270115C00610000 +1 spy270115c00612500 @1cr")
    assert doc["legs"] == [option("sell", 610), option("buy", 612.5)]
    assert validate(doc) == []
    assert to_compact(doc) == "OTF1 SPY -1 2027-01-15 610C +1 2027-01-15 612.5C @1cr"


def test_compact_occ_symbol_sets_root_when_it_differs():
    doc = from_compact("OTF1 ^SPX -1 SPXW270122P06700000 +1 SPXW270122P06650000 mult=100")
    assert [leg["root"] for leg in doc["legs"]] == ["SPXW", "SPXW"]
    assert doc["legs"][1]["multiplier"] == 100
    assert to_compact(doc).startswith("OTF1 ^SPX -1 2027-01-22 6700P root=SPXW +1 ")
    adjusted = from_compact("OTF1 XYZ +1 XYZ1270115C00100000 mult=50")
    assert adjusted["legs"][0]["root"] == "XYZ1"
    assert adjusted["legs"][0]["expiration"] == "2027-01-15"
    assert validate(adjusted) == []


def test_compact_occ_symbol_with_bad_date_fails_validation():
    assert rules(from_compact("OTF1 SPY +1 SPY271315C00610000")) == {"schema"}
    assert rules(from_compact("OTF1 SPY +1 SPY270230C00610000")) == {"V5"}


@pytest.mark.parametrize("text", [
    "",
    "OTF1 /ES +1 ES270319C07200000 fut=2027-03 mult=50",
    "OTF1 SPY +1 SPY270115C00610000 root=SPY",
    "OTF1 SPY +1 SPY270115C0061000",
    "OTF1 SPY +1 SPY 270115C00610000",
    "SPY +1 2027-01-15 600C",
    "OTF2 SPY +1 2027-01-15 600C",
    "OTF1 SPY",
    "OTF1 SPY 1 2027-01-15 600C",
    "OTF1 SPY +1 2027-01-15",
    "OTF1 SPY +1 2027-01-15 600",
    "OTF1 SPY +1 15JAN27 600C",
    "OTF1 SPY +1 2027-01-15 600C @1.25",
    "OTF1 SPY +1 2027-01-15 600C @-1.25db",
    "OTF1 SPY +1 2027-01-15 600C tif=day",
    "OTF1 SPY +1 2027-01-15 600C @1db tif=day tif=gtc",
    "OTF1 SPY +1 2027-01-15 600C @1db bogus=1",
    "OTF1 SPY +1 2027-01-15 600C @1db root=SPYX",
    "OTF1 SPY +1 2027-01-15 600C @1db extra",
    "OTF1 SPY +1 2027-01-15 600C ref=600",
    "OTF1 SPY +1 2027-01-15 600C dte=1.5",
    "OTF1 /ES +1 FUT mult=50",
    "OTF1 SPY -1 45dte 16dP",
    "OTF1 SPY -1 45dte 0dP",
    "OTF1 SPY -1 45dte 1.0dP",
    "OTF1 SPY -1 45dte",
    "OTF1 SPY -1 45 dte 0.16dP",
    "OTF1 SPY -1 45dte 0.16dP +1 45dte L0-5P",
    "OTF1 SPY -1 45dte 0.16dP +1 45dte L1*5P",
    "OTF1 SPY -1 45dte 0.16dP +1 45dte L1-5",
])
def test_compact_syntax_errors(text):
    with pytest.raises(CompactError):
        from_compact(text)


def test_compact_parse_result_still_needs_validation():
    doc = from_compact("OTF1 SPY +2 2027-01-15 600C -2 2027-01-15 610C @1db tif=fok")
    assert rules(doc) == {"schema"}
    doc["entry"]["tif"] = "day"
    assert rules(doc) == {"V7"}


def test_core_drops_only_informational_members():
    doc = load("iron-condor")
    kept = core(copy.deepcopy(doc))
    assert set(doc) - set(kept) == {"id", "created", "author", "strategy", "thesis", "analytics"}
    assert all("quote" not in leg and "occ" not in leg for leg in kept["legs"])
    assert "note" not in kept["exit"]
    assert kept["entry"] == doc["entry"]


# ---- command line --------------------------------------------------------

def test_cli(tmp_path, capsys):
    good = str(EXAMPLES[0])
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(trade(option(ratio=2))))
    assert main(["validate", good]) == 0
    assert main(["validate", good, str(bad)]) == 1
    assert "V7" in capsys.readouterr().err
    assert main(["to-compact", good]) == 0
    assert capsys.readouterr().out.startswith("OTF1 ")
    assert main(["from-compact", "OTF1 SPY +1 2027-01-15 600C"]) == 0
    assert json.loads(capsys.readouterr().out)["underlying"]["symbol"] == "SPY"
    assert main(["from-compact", "nonsense"]) == 2
    assert main(["validate", str(tmp_path / "missing.json")]) == 2


# ---- viewer test vectors -------------------------------------------------

def test_viewer_vectors_are_current():
    """viewer/tests/vectors.json must match what the generator prints today."""
    import importlib.util

    tests_dir = Path(__file__).resolve().parent.parent / "viewer" / "tests"
    spec = importlib.util.spec_from_file_location("generate_vectors", tests_dir / "generate-vectors.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.render() == (tests_dir / "vectors.json").read_text(encoding="utf-8"), (
        "stale vectors: run python viewer/tests/generate-vectors.py > viewer/tests/vectors.json"
    )
