// Static tests of viewer/index.html. No browser: the tests read the HTML
// text and run the otf-core block through load.mjs.
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { load } from "./load.mjs";

const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
const exampleDir = new URL("../../examples/", import.meta.url);
const OTF = load();

function block(id) {
  const match = html.match(new RegExp(`<script id="${id}">([\\s\\S]*?)<\\/script>`));
  assert.ok(match, `there is no <script id="${id}"> block`);
  return match[1];
}

// --- structure ---------------------------------------------------------------

test("both script blocks exist", () => {
  block("otf-core");
  block("otf-page");
});

for (const id of ["otf-input", "otf-chart", "otf-details", "otf-error"]) {
  test(`the page has an element with id "${id}"`, () => {
    assert.match(html, new RegExp(`id="${id}"`));
  });
}

test("the error box is a live alert region", () => {
  assert.match(html, /<div id="otf-error"[^>]*role="alert"/);
});

test("the input is a textarea", () => {
  assert.match(html, /<textarea[^>]*id="otf-input"/);
});

test("the stylesheet holds no two-column grid rule", () => {
  const style = html.match(/<style>([\s\S]*?)<\/style>/);
  assert.ok(style, "the page has no <style> block");
  assert.equal(style[1].includes("grid-template-columns: 3fr 2fr"), false,
    "the two-column layout rule is still in the stylesheet");
});

test("the chart element comes before the details element", () => {
  assert.ok(html.indexOf('id="otf-chart"') < html.indexOf('id="otf-details"'),
    "otf-details does not come after otf-chart");
});

test("the page script passes a width to renderSvg and follows size changes", () => {
  const page = block("otf-page");
  assert.match(page, /OTF\.renderSvg\([^)]*\bwidth\b/, "renderSvg is not called with a width");
  assert.match(page, /chart\.clientWidth|clientWidth/, "the page never measures the chart container");
  assert.ok(/ResizeObserver/.test(page) || /addEventListener\("resize"/.test(page),
    "the page never listens for a size change");
});

// --- self-containment ---------------------------------------------------------

test("no external URL in a src or href", () => {
  assert.equal(/(?:src|href)\s*=\s*"(?:https?:)?\/\//.test(html), false);
});

test("the page makes no network requests", () => {
  assert.equal(/\bfetch\s*\(|XMLHttpRequest/.test(html), false);
});

test("every innerHTML assignment comes from an OTF function", () => {
  const bad = html
    .split("\n")
    .filter((line) => line.includes("innerHTML"))
    .filter((line) => !line.includes("innerHTML = OTF."));
  assert.deepEqual(bad, []);
});

test("the file is under 80 KB", () => {
  assert.ok(Buffer.byteLength(html, "utf8") < 80000, "the file is 80 KB or more");
});

// --- the otf-page block holds no prose of its own ------------------------------

test("the otf-page block has no quoted string of three or more words", () => {
  const page = block("otf-page");
  const strings = page.match(/(['"])((?:\\.|(?!\1)[^\\])*)\1/g) || [];
  for (const s of strings) {
    const words = s.slice(1, -1).split(/\s+/).filter((w) => w.length > 0);
    assert.ok(words.length < 3, `the page script holds prose: ${s}`);
  }
});

test("the otf-page script uses OTF for all of its user-facing text", () => {
  const page = block("otf-page");
  assert.ok(page.includes("OTF.messages."), "the page script never reads OTF.messages");
});

// --- the three example buttons --------------------------------------------------

const examples = [...html.matchAll(/data-example="([^"]+)"/g)].map((m) => m[1]);

test("the page has three example buttons", () => {
  assert.equal(examples.length, 3);
});

for (const [i, text] of examples.entries()) {
  test(`example ${i} parses and is drawable or has a reason`, () => {
    const doc = OTF.parse(text);
    const result = OTF.payoff(doc);
    assert.ok(
      result.drawable || (typeof result.reason === "string" && result.reason.length > 0),
      `example ${i} is neither drawable nor reasoned`,
    );
    // And the details panel builds from it without throwing.
    const markup = OTF.renderDetails(doc, result);
    assert.equal(typeof markup, "string");
    assert.ok(markup.length > 0);
  });
}

// --- renderDetails escapes what it does not own --------------------------------

test("renderDetails escapes document strings", () => {
  const text =
    '{"otf":"1.0","underlying":{"symbol":"SPY","type":"equity"},' +
    '"legs":[{"type":"option","action":"buy","ratio":1,"expiration":"2027-01-15","strike":600,"right":"call"}],' +
    '"thesis":"<script>alert(1)</script>","strategy":"x & y","author":"a<b>"}';
  const doc = OTF.parse(text);
  const markup = OTF.renderDetails(doc, OTF.payoff(doc));
  assert.ok(markup.includes("&lt;script&gt;"), "the thesis is not escaped");
  assert.ok(markup.includes("x &amp; y"), "the strategy is not escaped");
  assert.ok(markup.includes("a&lt;b&gt;"), "the author is not escaped");
  assert.equal(markup.includes("<script>"), false, "raw markup reached the details panel");
});

test("renderDetails shows the author name of an author object", () => {
  const text = readFileSync(new URL("iron-condor.otf.json", exampleDir), "utf8");
  const doc = OTF.parse(text);
  const markup = OTF.renderDetails(doc, OTF.payoff(doc));
  assert.ok(markup.includes("Example Research"), "the author name is missing from the details panel");
});

test("the SPX chart draws the exit level exactly once", () => {
  const text = readFileSync(new URL("spx-put-credit-spread.otf.json", exampleDir), "utf8");
  const doc = OTF.parse(text);
  const svg = OTF.renderSvg(doc, OTF.payoff(doc), { width: 1080 });
  const count = (needle) => svg.split(needle).length - 1;
  assert.equal(count(OTF.messages.chartExitBelow), 1, "the exit-below level is not drawn exactly once");
  if (doc.exit && typeof doc.exit.underlyingAbove === "number") {
    assert.equal(count(OTF.messages.chartExitAbove), 1, "the exit-above level is not drawn exactly once");
  }
});

test("renderDetails shows a template leg with its selectors", () => {
  const doc = OTF.parse("OTF1 SPY -1 45dte 0.16dP +1 45dte L1-5P @0.8cr tp=50% sl=200% dte=21");
  const markup = OTF.renderDetails(doc, OTF.payoff(doc));
  assert.ok(markup.includes("45"), "the days-out selector is missing");
  assert.ok(markup.includes("0.16"), "the delta selector is missing");
  assert.ok(markup.includes("Take profit at 50 percent"), "the exit plan is missing");
  assert.ok(markup.includes("200 percent"), "the stop loss is missing");
  assert.ok(markup.includes("21 days to expiration"), "the exit dte is missing");
});