import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { load } from "./load.mjs";

const OTF = load();
const exampleDir = new URL("../../examples/", import.meta.url);

function docOf(name) {
  return OTF.parse(readFileSync(new URL(`${name}.otf.json`, exampleDir), "utf8"));
}

// Objects built inside the vm context come from another realm, so deep
// comparison needs a copy in this realm's own prototypes.
function sameRealm(value) {
  return structuredClone(JSON.parse(JSON.stringify(value)));
}

function closeTo(actual, expected, what) {
  assert.ok(Math.abs(actual - expected) <= 0.005, `${what}: expected ${expected}, got ${actual}`);
}

// --- examples with analytics agree with the author's figures ----------------

const analyticsCases = [
  ["qqq-iron-condor", { maxProfit: 543, maxLoss: 957, breakevens: [574.57, 685.43] }],
  ["iron-condor", { maxProfit: 125, maxLoss: 375, breakevens: [588.75, 611.25] }],
  ["covered-call", { maxProfit: 2160, maxLoss: 47840, breakevens: [478.4] }],
  ["call-ratio-backspread", { maxProfit: "unlimited", maxLoss: 1500, breakevens: [210] }],
  ["es-short-strangle", { maxProfit: 4750, maxLoss: "unlimited", breakevens: [6405, 7395] }],
];

for (const [name, expected] of analyticsCases) {
  test(`payoff matches the author's analytics: ${name}`, () => {
    const doc = docOf(name);
    const onFile = doc.analytics;
    assert.ok(onFile, `${name} should carry analytics`);
    const result = OTF.payoff(doc);
    assert.equal(result.drawable, true);
    if (expected.maxProfit === "unlimited") {
      assert.equal(result.maxProfit, "unlimited", `${name} maxProfit`);
    } else {
      closeTo(result.maxProfit, expected.maxProfit, `${name} maxProfit`);
      closeTo(result.maxProfit, onFile.maxProfit, `${name} maxProfit vs file`);
    }
    if (expected.maxLoss === "unlimited") {
      assert.equal(result.maxLoss, "unlimited", `${name} maxLoss`);
    } else {
      closeTo(result.maxLoss, expected.maxLoss, `${name} maxLoss`);
      closeTo(result.maxLoss, onFile.maxLoss, `${name} maxLoss vs file`);
    }
    assert.deepEqual(sameRealm(result.breakevens), expected.breakevens);
    assert.deepEqual(sameRealm(result.breakevens), sameRealm(onFile.breakevens));
  });
}

// --- bull-call-spread, no analytics on the file ------------------------------

test("payoff of bull-call-spread: 580 profit, 420 loss, breakeven 604.2", () => {
  const result = OTF.payoff(docOf("bull-call-spread"));
  assert.equal(result.drawable, true);
  assert.equal(result.costKnown, true);
  closeTo(result.maxProfit, 580, "maxProfit");
  closeTo(result.maxLoss, 420, "maxLoss");
  assert.deepEqual(sameRealm(result.breakevens), [604.2]);
  assert.equal(result.quantity, 2);
  assert.equal(result.multiplier, 100);
});

// --- not drawable ------------------------------------------------------------

for (const name of ["calendar-spread", "template-iron-condor", "template-put-credit-spread"]) {
  test(`payoff of ${name} is not drawable`, () => {
    const result = OTF.payoff(docOf(name));
    assert.equal(result.drawable, false);
    assert.equal(typeof result.reason, "string");
    assert.ok(result.reason.length > 0);
    assert.ok(Array.isArray(result.strikes));
    assert.equal(typeof result.multiplier, "number");
  });
}

test("a template keeps the fixed strikes it does have", () => {
  // template-iron-condor legs carry expiration but no fixed strikes
  const result = OTF.payoff(docOf("template-iron-condor"));
  assert.equal(result.drawable, false);
  assert.deepEqual(sameRealm(result.strikes), []);
  assert.equal(result.quantity, 1);
});

// --- market order and missing entry ------------------------------------------

for (const name of ["es-covered-call", "long-call"]) {
  test(`payoff of ${name}: cost unknown but drawable`, () => {
    const result = OTF.payoff(docOf(name));
    assert.equal(result.costKnown, false);
    assert.equal(result.drawable, true);
    assert.deepEqual(sameRealm(result.breakevens), []);
    assert.equal(result.maxProfit, null);
    assert.equal(result.maxLoss, null);
    assert.equal(result.targets, null);
  });
}

test("the multiplier of a futures trade comes from the leg", () => {
  const result = OTF.payoff(docOf("es-covered-call"));
  assert.equal(result.multiplier, 50);
});

test("an unknown cost shows the value at expiration", () => {
  const result = OTF.payoff(docOf("long-call"));
  assert.equal(result.pnl(0), 0);
  assert.equal(result.pnl(250), 0);
  assert.equal(result.pnl(300), 50 * 100);
});

// --- pnl points ---------------------------------------------------------------

test("pnl of the QQQ iron condor at three prices", () => {
  const result = OTF.payoff(docOf("qqq-iron-condor"));
  closeTo(result.pnl(0), -957, "pnl(0)");
  closeTo(result.pnl(630), 543, "pnl(630)");
  closeTo(result.pnl(700), -957, "pnl(700)");
  assert.equal(result.upperSlope, 0);
});

test("vertices sit at 0 and at every strike, sorted", () => {
  const result = OTF.payoff(docOf("iron-condor"));
  assert.deepEqual(sameRealm(result.vertices).map((v) => v.x), [0, 585, 590, 610, 615]);
  assert.deepEqual(sameRealm(result.strikes), [585, 590, 610, 615]);
});

// --- exit plan targets ---------------------------------------------------------

test("targets of iron-condor: profit 62.5 from a 50 percent target on a 1.25 credit", () => {
  const result = OTF.payoff(docOf("iron-condor"));
  closeTo(result.targets.profit, 62.5, "targets.profit");
  closeTo(result.targets.loss, 250, "targets.loss");
});

test("targets exist for every drawable trade with a known cost", () => {
  const result = OTF.payoff(docOf("covered-call"));
  // the file has no exit plan, so both targets are null
  assert.deepEqual(sameRealm(result.targets), { profit: null, loss: null });
});