import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { load, loadCoreText } from "./load.mjs";

const OTF = load();
const here = new URL(".", import.meta.url);

const vectors = JSON.parse(readFileSync(new URL("vectors.json", here), "utf8"));

function isOtfError(err) {
  return err instanceof OTF.Error;
}

// Objects built inside the vm context come from another realm, so deep
// comparison needs a copy in this realm's own prototypes.
function sameRealm(value) {
  return structuredClone(JSON.parse(JSON.stringify(value)));
}

// --- vectors: every canonical compact string parses to its core model -----

test("vectors.json has the twelve examples", () => {
  assert.equal(vectors.length, 12);
});

for (const vector of vectors) {
  test(`parse(vector.compact) deep-equals vector.core: ${vector.name}`, () => {
    assert.deepStrictEqual(sameRealm(OTF.parse(vector.compact)), sameRealm(vector.core));
  });
}

// --- JSON examples: legs match the file's legs -----------------------------

const exampleDir = new URL("../../examples/", import.meta.url);
const exampleFiles = readdirSync(exampleDir)
  .filter((name) => name.endsWith(".otf.json"))
  .sort();

test("there are example JSON files to check", () => {
  assert.ok(exampleFiles.length >= 12);
});

for (const file of exampleFiles) {
  test(`OTF.parse of ${file} returns the file's legs`, () => {
    const doc = JSON.parse(readFileSync(new URL(file, exampleDir), "utf8"));
    const parsed = OTF.parse(readFileSync(new URL(file, exampleDir), "utf8"));
    assert.deepStrictEqual(sameRealm(parsed.legs), sameRealm(doc.legs));
  });
}

// --- case and whitespace tolerance -----------------------------------------

test("input is accepted in either letter case and with extra whitespace", () => {
  const canonical = "OTF1 SPY -1 2027-01-22 610P root=SPYX +1 2027-01-22 600P root=SPYX @1.5cr tif=gtc";
  const loose = "  otf1  spy -1 2027-01-22 610p ROOT=spyx +1 2027-01-22 600P Root=SPYX  @1.5CR TIF=GTC ";
  assert.deepStrictEqual(sameRealm(OTF.parse(loose)), sameRealm(OTF.parse(canonical)));
});

// --- OCC symbols as legs (spec section 7.5) --------------------------------

test("an OCC symbol parses to the same leg as a date and strike", () => {
  const occ = OTF.parse("OTF1 SPY +1 SPY270115C00610000");
  const dated = OTF.parse("OTF1 SPY +1 2027-01-15 610C");
  assert.deepStrictEqual(sameRealm(occ.legs), sameRealm(dated.legs));
  assert.deepStrictEqual(sameRealm(occ.legs[0]), {
    type: "option",
    action: "buy",
    ratio: 1,
    expiration: "2027-01-15",
    strike: 610,
    right: "call",
  });
});

// --- rejected inputs ---------------------------------------------------------

const rejected = [
  ["text that does not start with OTF1", "SPY +1 2027-01-15 600C"],
  ["an unknown attribute key", "OTF1 SPY +1 2027-01-15 600C @1db bogus=1"],
  ["a repeated attribute key", "OTF1 SPY +1 2027-01-15 600C @1db tif=day tif=gtc"],
  ["a leg attribute away from its leg", "OTF1 SPY +1 2027-01-15 600C @1db root=SPYX"],
  ["ref without asof", "OTF1 SPY +1 2027-01-15 600C ref=600"],
  ["a whole-number attribute with a fraction", "OTF1 SPY +1 2027-01-15 600C dte=1.5"],
  ["a delta above 1", "OTF1 SPY -1 45dte 16dP"],
  ["a missing strike", "OTF1 SPY -1 45dte"],
  ["a missing leg", "OTF1 SPY @1db"],
  ["an OCC symbol for a future option", "OTF1 /ES +1 ES270319C07200000 fut=2027-03 mult=50"],
  ["root after an OCC symbol", "OTF1 SPY +1 SPY270115C00610000 root=SPY"],
  ["a truncated OCC symbol", "OTF1 SPY +1 SPY270115C0061000"],
  ["an invalid leg instrument", "OTF1 SPY -1 45dte 0.16dP +1 45dte L1*5P"],
  ["broken JSON", "{ not json at all"],
  ["JSON that is not an object", "[1, 2, 3]"],
  ["JSON with the wrong major version", '{"otf": "2.0", "underlying": {"symbol": "SPY", "type": "equity"}, "legs": []}'],
  ["JSON with a bad underlying type", '{"otf": "1.0", "underlying": {"symbol": "SPY", "type": "widget"}, "legs": [{"type": "option", "action": "buy", "ratio": 1, "right": "call", "expiration": "2027-01-15", "strike": 600}]}'],
  ["JSON with a leg that has no ratio", '{"otf": "1.0", "underlying": {"symbol": "SPY", "type": "equity"}, "legs": [{"type": "option", "action": "buy", "right": "call", "expiration": "2027-01-15", "strike": 600}]}'],
];

for (const [what, text] of rejected) {
  test(`rejected: ${what}`, () => {
    assert.throws(() => OTF.parse(text), isOtfError);
  });
}

// --- basic JSON checks that pass --------------------------------------------

test("a minimal JSON trade parses", () => {
  const doc = OTF.parse('{"otf": "1.0", "underlying": {"symbol": "SPY", "type": "equity"}, "legs": [{"type": "stock", "action": "buy", "ratio": 100}]}');
  assert.equal(doc.otf, "1.0");
  assert.equal(doc.legs.length, 1);
});

test("unknown and x- members pass through untouched", () => {
  const doc = OTF.parse('{"otf": "1.0", "x-note": "hi", "underlying": {"symbol": "SPY", "type": "equity", "x-root": "SPYW"}, "legs": [{"type": "stock", "action": "buy", "ratio": 100, "x-tag": 1}]}');
  assert.equal(doc["x-note"], "hi");
  assert.equal(doc.underlying["x-root"], "SPYW");
  assert.equal(doc.legs[0]["x-tag"], 1);
});

// --- escape -------------------------------------------------------------------

test("escape makes text safe for HTML and SVG", () => {
  assert.equal(OTF.escape(`<a href="x">&'</a>`), "&lt;a href=&quot;x&quot;&gt;&amp;&#39;&lt;/a&gt;");
  assert.equal(OTF.escape(42), "42");
});

// --- every error message comes from OTF.messages ------------------------------

test("no error is thrown with a literal string", () => {
  const core = loadCoreText();
  assert.ok(
    !/new OTF\.Error\(\s*["'`]/.test(core),
    "the otf-core block holds a literal error message; move it into OTF.messages",
  );
});