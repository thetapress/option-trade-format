import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { load } from "./load.mjs";

const OTF = load();
const vectors = JSON.parse(readFileSync(new URL("./vectors.json", import.meta.url), "utf8"));
const exampleDir = new URL("../../examples/", import.meta.url);

function fmt(v) {
  return String(Math.round(v * 100) / 100);
}

// The label the redesigned renderSvg puts on a fixed strike, such as
// "+565P" or "-2 600C". The ratio appears only when it is not 1.
function legLabel(leg) {
  const sign = leg.action === "buy" ? "+" : "-";
  const right = leg.right === "call" ? "C" : "P";
  const ratio = leg.ratio !== 1 ? `${leg.ratio} ` : "";
  return `${sign}${ratio}${fmt(leg.strike)}${right}`;
}

function chartOf(text) {
  const doc = OTF.parse(text);
  return { doc, svg: OTF.renderSvg(doc, OTF.payoff(doc)) };
}

function descOf(svg) {
  const m = svg.match(/<desc[^>]*>([\s\S]*?)<\/desc>/);
  assert.ok(m, "the chart has no <desc>");
  return m[1];
}

function svgOutsideDesc(svg) {
  return svg.replace(/<desc[^>]*>[\s\S]*?<\/desc>/g, "");
}

// Every <text> element: its content and placement attributes.
function textItems(svg) {
  return [...svg.matchAll(/<text([^>]*)>([\s\S]*?)<\/text>/g)].map((m) => {
    const attrs = m[1];
    const get = (name) => {
      const a = attrs.match(new RegExp(`${name}="([^"]*)"`));
      return a ? a[1] : null;
    };
    return {
      content: m[2].replace(/&\w+;/g, "x"),
      x: Number(get("x")),
      y: Number(get("y")),
      anchor: get("text-anchor") || "start",
      size: Number(get("font-size")),
      bold: get("font-weight") === "bold",
    };
  });
}

// An estimated box for one text element, from x, y, anchor, size and length.
function textBox(item) {
  const w = item.content.length * item.size * 0.62 * (item.bold ? 1.08 : 1);
  const x0 = item.anchor === "end" ? item.x - w : item.anchor === "start" ? item.x : item.x - w / 2;
  return { x0, x1: x0 + w, y0: item.y - item.size, y1: item.y + 3 };
}

function overlap(a, b) {
  return a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
}

// --- every vector and every example ------------------------------------------

const cases = [
  ...vectors.map((v) => [v.name, v.compact]),
  ...readdirSync(exampleDir)
    .filter((name) => name.endsWith(".otf.json"))
    .map((name) => [name, readFileSync(new URL(name, exampleDir), "utf8")]),
];

for (const [name, text] of cases) {
  test(`chart of ${name} is a clean SVG with a label for every fixed strike`, () => {
    const { doc, svg } = chartOf(text);
    assert.equal(typeof svg, "string");
    assert.ok(svg.startsWith("<svg"), `${name}: does not start with <svg`);
    assert.ok(svg.endsWith("</svg>"), `${name}: does not end with </svg>`);
    for (const bad of ["NaN", "undefined", "Infinity"]) {
      assert.ok(!svg.includes(bad), `${name}: output contains ${bad}`);
    }
    for (const leg of doc.legs) {
      if (leg.type === "option" && typeof leg.strike === "number") {
        assert.ok(svg.includes(legLabel(leg)), `${name}: no label for the leg ${legLabel(leg)}`);
      }
    }
    assert.ok(svg.includes('role="img"'), `${name}: no img role`);
    assert.ok(svg.includes("<title"), `${name}: no title`);
    assert.ok(svg.includes("<desc"), `${name}: no desc`);
  });
}

// --- drawable charts hold the curve -------------------------------------------

for (const name of ["qqq-iron-condor", "covered-call", "es-short-strangle"]) {
  test(`drawable chart of ${name} holds the payoff path`, () => {
    const { svg } = chartOf(readFileSync(new URL(`${name}.otf.json`, exampleDir), "utf8"));
    assert.ok(svg.includes('class="otf-curve"'), `${name}: no payoff path`);
  });
}

// --- the new design is present, and the old marks are gone ---------------------

test("the QQQ chart holds the new design markers", () => {
  const { svg } = chartOf(readFileSync(new URL("qqq-iron-condor.otf.json", exampleDir), "utf8"));
  assert.ok(svg.includes("--otf-curve"), "no --otf-curve custom property");
  assert.ok(svg.includes("--otf-spot"), "no --otf-spot custom property");
  assert.ok(svg.includes("<linearGradient"), "no gradient definition for the fills");
  assert.ok(svg.includes("spot 643.89"), "no bold spot label");
});

function qqqDoc() {
  const doc = OTF.parse(readFileSync(new URL("qqq-iron-condor.otf.json", exampleDir), "utf8"));
  return { doc, result: OTF.payoff(doc) };
}

test("every text element in the 1080-wide QQQ chart is font-size 20", () => {
  const { doc, result } = qqqDoc();
  const svg = OTF.renderSvg(doc, result, { width: 1080 });
  const items = textItems(svg);
  assert.ok(items.length > 0, "the chart draws no text at all");
  for (const item of items) {
    assert.equal(item.size, 20, `a text element is not font-size 20: ${item.content}`);
  }
});

test("every text element in the 360-wide QQQ chart is font-size 13", () => {
  const { doc, result } = qqqDoc();
  const svg = OTF.renderSvg(doc, result, { width: 360 });
  const items = textItems(svg);
  assert.ok(items.length > 0, "the chart draws no text at all");
  for (const item of items) {
    assert.equal(item.size, 13, `a text element is not font-size 13: ${item.content}`);
  }
});

test("the viewBox width equals the width option", () => {
  const { doc } = chartOf(readFileSync(new URL("iron-condor.otf.json", exampleDir), "utf8"));
  const svg = OTF.renderSvg(doc, OTF.payoff(doc), { width: 800 });
  assert.match(svg, /viewBox="0 0 800 /);
});

test("the default chart uses a viewBox 1080 wide", () => {
  const { doc } = chartOf(readFileSync(new URL("iron-condor.otf.json", exampleDir), "utf8"));
  const svg = OTF.renderSvg(doc, OTF.payoff(doc));
  assert.match(svg, /viewBox="0 0 1080 /);
});

test("the QQQ chart has at least five ruler price labels", () => {
  const { svg } = chartOf(readFileSync(new URL("qqq-iron-condor.otf.json", exampleDir), "utf8"));
  const bold = textItems(svg).filter((t) => t.bold);
  // The ruler labels are bold price labels; the spot label is bold too.
  assert.ok(bold.length >= 5, `only ${bold.length} bold labels, expected at least 5`);
});

test("the QQQ chart holds the break-evens only in the desc", () => {
  const { svg } = chartOf(readFileSync(new URL("qqq-iron-condor.otf.json", exampleDir), "utf8"));
  const desc = descOf(svg);
  for (const figure of ["574.57", "685.43"]) {
    assert.ok(desc.includes(figure), `${figure} is missing from the desc`);
    assert.ok(!svgOutsideDesc(svg).includes(figure), `${figure} is drawn on the chart`);
  }
});

test("the QQQ chart drops the old corner labels and axis titles", () => {
  const { svg } = chartOf(readFileSync(new URL("qqq-iron-condor.otf.json", exampleDir), "utf8"));
  const outside = svgOutsideDesc(svg);
  assert.ok(!outside.includes(OTF.messages.chartMaxProfit), "a Max profit label is on the chart");
  assert.ok(!outside.includes(OTF.messages.chartMaxLoss), "a Max loss label is on the chart");
  assert.ok(!outside.includes("Underlying price"), "the x axis title is still drawn");
  assert.ok(!outside.includes("Profit and loss"), "the y axis title is still drawn");
  assert.ok(!/<circle/.test(outside), "a marker sits on the chart");
});

test("the QQQ chart labels every fixed strike near the zero line", () => {
  const { svg } = chartOf(readFileSync(new URL("qqq-iron-condor.otf.json", exampleDir), "utf8"));
  for (const label of ["+565P", "-580P", "-680C", "+695C"]) {
    assert.ok(svg.includes(label), `no strike label ${label}`);
  }
  // The old top labels carried the ratio even when it was 1.
  assert.ok(!svg.includes("+1 565P"), "the old ratio label form is still used");
});

// --- no two labels overlap ------------------------------------------------------

for (const name of ["qqq-iron-condor", "iron-condor"]) {
  for (const width of [1080, 720, 360]) {
    test(`no two text elements overlap in the ${name} chart at width ${width}`, () => {
      const doc = OTF.parse(readFileSync(new URL(`${name}.otf.json`, exampleDir), "utf8"));
      const svg = OTF.renderSvg(doc, OTF.payoff(doc), { width });
      const boxes = textItems(svg).map(textBox);
      for (let i = 0; i < boxes.length; i++) {
        for (let j = i + 1; j < boxes.length; j++) {
          assert.ok(!overlap(boxes[i], boxes[j]),
            `labels ${i} and ${j} overlap: ` +
            JSON.stringify(boxes[i]) + " vs " + JSON.stringify(boxes[j]));
        }
      }
    });
  }
}

// --- untrusted text never becomes markup --------------------------------------

test("a document with script tags in the symbol and thesis draws no script tag", () => {
  const text = JSON.stringify({
    otf: "1.0",
    strategy: "<script>",
    underlying: { symbol: "<script>", type: "equity" },
    thesis: "<script>alert(1)</script>",
    legs: [
      { type: "option", action: "sell", ratio: 1, expiration: "2027-01-15", strike: 580, right: "put" },
      { type: "option", action: "buy", ratio: 1, expiration: "2027-01-15", strike: 565, right: "put" },
    ],
  });
  const { svg } = chartOf(text);
  assert.ok(!svg.includes("<script"), "output contains a raw script tag");
  assert.ok(svg.includes("&lt;script&gt;"), "the escaped symbol is missing");
});

// --- not drawable --------------------------------------------------------------

test("an exit label beside the spot label moves and the spot label does not", () => {
  // The reference price sits at the same price as the exit-below level, so
  // both labels want the same place at the top of the chart.
  const text = JSON.stringify({
    otf: "1.0",
    underlying: { symbol: "TEST", type: "equity" },
    legs: [
      { type: "option", action: "sell", ratio: 1, expiration: "2027-01-15", strike: 100, right: "call" },
      { type: "option", action: "buy", ratio: 1, expiration: "2027-01-15", strike: 90, right: "put" },
    ],
    entry: { type: "limit", price: 1, effect: "credit" },
    exit: { underlyingBelow: 95 },
    reference: { asOf: "2026-12-07T15:30:00Z", underlyingPrice: 95 },
  });
  for (const width of [1080, 720, 360]) {
    const doc = OTF.parse(text);
    const svg = OTF.renderSvg(doc, OTF.payoff(doc), { width });
    const lineX = spotLineX(svg);
    const t = spotLabel(svg);
    assert.equal(t.anchor, "middle", `at width ${width}: the spot label is not middle anchored`);
    assert.ok(Math.abs(t.x - lineX) <= 1,
      `at width ${width}: the spot label moved off its line`);
    const boxes = textItems(svg).map(textBox);
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        assert.ok(!overlap(boxes[i], boxes[j]), `labels overlap at width ${width}`);
      }
    }
  }
});

test("the calendar spread chart holds the reason and no payoff path", () => {
  const text = readFileSync(new URL("calendar-spread.otf.json", exampleDir), "utf8");
  const doc = OTF.parse(text);
  const result = OTF.payoff(doc);
  assert.equal(result.drawable, false);
  const svg = OTF.renderSvg(doc, result);
  assert.ok(svg.startsWith("<svg") && svg.endsWith("</svg>"));
  // The reason is wrapped into lines, so check its first words stay together.
  assert.ok(svg.includes(result.reason.split(" ").slice(0, 4).join(" ")), "the reason text is missing");
  assert.ok(!svg.includes('class="otf-curve"'), "a payoff path was drawn");
  // Both legs sit on one strike: one shared line and two stacked labels.
  assert.ok(svg.includes("-520C") && svg.includes("+520C"), "the strike labels are missing");
});

for (const name of ["template-iron-condor", "template-put-credit-spread"]) {
  test(`a pure template chart holds only the reason text: ${name}`, () => {
    const text = readFileSync(new URL(`${name}.otf.json`, exampleDir), "utf8");
    const doc = OTF.parse(text);
    const result = OTF.payoff(doc);
    assert.equal(result.drawable, false);
    const svg = OTF.renderSvg(doc, result);
    assert.ok(svg.startsWith("<svg") && svg.endsWith("</svg>"));
    assert.ok(svg.includes(result.reason.split(" ").slice(0, 4).join(" ")));
    assert.ok(!svg.includes('class="otf-curve"'));
  });
}

// --- cost unknown --------------------------------------------------------------

test("a chart with no entry price says so", () => {
  const { svg } = chartOf(readFileSync(new URL("long-call.otf.json", exampleDir), "utf8"));
  assert.ok(svg.includes(OTF.messages.chartEntryUnknown), "no entry-unknown note");
  assert.ok(svg.includes('class="otf-curve"'), "no payoff path");
});

// --- exit and entry marks -------------------------------------------------------

// The markup outside <desc>, with the <defs> block removed. The only <rect>
// elements in defs are clip paths, so any other rect is a band on the chart.
function chartBody(svg) {
  return svgOutsideDesc(svg).replace(/<defs>[\s\S]*?<\/defs>/g, "");
}

test("the SPX chart draws no entry range but marks the exit level and the targets", () => {
  const { svg } = chartOf(readFileSync(new URL("spx-put-credit-spread.otf.json", exampleDir), "utf8"));
  const body = chartBody(svg);
  assert.ok(!body.includes("Entry range"), "the entry range label is still on the chart");
  assert.ok(!/<rect/.test(body), "a rect for the entry range band is still on the chart");
  assert.ok(svg.includes(OTF.messages.chartExitBelow), "no exit-below line");
  assert.match(svg, /Target \$[\d,]/, "no target label at the right end");
  assert.match(svg, /Stop \$[\d,]/, "no stop label at the right end");
  assert.ok(svg.includes("spot 6912.4"), "no spot label");
});

test("the iron-condor chart draws no entry range band or label", () => {
  const { svg } = chartOf(readFileSync(new URL("iron-condor.otf.json", exampleDir), "utf8"));
  const body = chartBody(svg);
  assert.ok(!body.includes("Entry range"), "the entry range label is still on the chart");
  assert.ok(!/<rect/.test(body), "a rect for the entry range band is still on the chart");
  // The range still widens the visible price range: 595 to 605 sits inside it.
  assert.ok(svg.includes("spot 600.12"), "the spot label is missing");
});

test("the iron-condor chart desc mentions the entry range", () => {
  const { svg } = chartOf(readFileSync(new URL("iron-condor.otf.json", exampleDir), "utf8"));
  const desc = descOf(svg);
  assert.ok(desc.includes("595"), "the entry minimum is missing from the desc");
  assert.ok(desc.includes("605"), "the entry maximum is missing from the desc");
});

// --- the spot label sits centered on the spot line -------------------------------

function spotLineX(svg) {
  const m = svg.match(/<line x1="([\d.]+)"[^>]*--otf-spot[^>]*\/>/);
  assert.ok(m, "no spot line in the chart");
  return Number(m[1]);
}

function spotLabel(svg) {
  const t = textItems(svg).find((it) => /^spot /.test(it.content));
  assert.ok(t, "no spot label in the chart");
  return t;
}

for (const name of ["iron-condor", "qqq-iron-condor"]) {
  for (const width of [1080, 720, 360]) {
    test(`the spot label is centered on the spot line in ${name} at width ${width}`, () => {
      const doc = OTF.parse(readFileSync(new URL(`${name}.otf.json`, exampleDir), "utf8"));
      const svg = OTF.renderSvg(doc, OTF.payoff(doc), { width });
      const lineX = spotLineX(svg);
      const t = spotLabel(svg);
      assert.equal(t.anchor, "middle", "the spot label is not middle anchored");
      assert.ok(Math.abs(t.x - lineX) <= 1,
        `the spot label x ${t.x} is not on the spot line x ${lineX}`);
    });
  }
}

test("the spot label stays inside the chart when the reference price is at the far right", () => {
  const text = JSON.stringify({
    otf: "1.0",
    underlying: { symbol: "TEST", type: "equity" },
    legs: [
      { type: "option", action: "sell", ratio: 1, expiration: "2027-01-15", strike: 100, right: "call" },
      { type: "option", action: "buy", ratio: 1, expiration: "2027-01-15", strike: 90, right: "put" },
    ],
    entry: { type: "limit", price: 1, effect: "credit" },
    // The exit level and the spot sit at the same price at the right edge,
    // so both labels want the same clamped place at the top of the chart.
    exit: { underlyingBelow: 200 },
    reference: { asOf: "2026-12-07T15:30:00Z", underlyingPrice: 200 },
  });
  for (const width of [1080, 720, 360]) {
    const doc = OTF.parse(text);
    const svg = OTF.renderSvg(doc, OTF.payoff(doc), { width });
    // The spot line sits at the right edge of the plot.
    const lineX = spotLineX(svg);
    assert.ok(lineX > width * 0.9, `at width ${width}: the spot line is not at the far right (x ${lineX})`);
    const t = spotLabel(svg);
    const box = textBox(t);
    assert.ok(box.x0 >= 0 && box.x1 <= width,
      `at width ${width}: the spot label box ${JSON.stringify(box)} leaves the chart`);
    // The label shifts only as far as needed to stay inside the chart.
    const font = Math.min(20, Math.max(13, width / 54));
    const half = t.content.length * font * 0.62 * 1.08 / 2;
    const clamped = Math.min(Math.max(lineX, half + 1), width - half - 1);
    assert.ok(Math.abs(t.x - clamped) <= 1,
      `at width ${width}: the spot label x ${t.x} is not the minimal shift ${clamped}`);
    const topRow = Math.round((font + 6) * 2.2) - 8;
    assert.ok(Math.abs(t.y - topRow) <= 1,
      `at width ${width}: the spot label left the top row (y ${t.y}, top row ${topRow})`);
    const boxes = textItems(svg).map(textBox);
    for (let i = 0; i < boxes.length; i++) {
      for (let j = i + 1; j < boxes.length; j++) {
        assert.ok(!overlap(boxes[i], boxes[j]), `labels overlap at width ${width}`);
      }
    }
  }
});

// --- unlimited labels -------------------------------------------------------------

test("an unlimited risk chart says so in the desc, not on the chart", () => {
  const { svg } = chartOf(readFileSync(new URL("es-short-strangle.otf.json", exampleDir), "utf8"));
  assert.ok(svg.includes(OTF.messages.chartDescUnlimitedLoss), "the desc never says the loss is unlimited");
  const outside = svgOutsideDesc(svg);
  assert.ok(!outside.includes(OTF.messages.chartMaxLoss), "a Max loss label is on the chart");
  assert.ok(!outside.includes(OTF.messages.chartMaxProfit), "a Max profit label is on the chart");
});

// --- the thickness of the strike and spot lines ------------------------------------

// The stroke-width of every <line> element with the given class, in the
// order the lines appear. null means the line carries no stroke-width.
function strokeWidths(svg, cls) {
  return [...svg.matchAll(new RegExp(`<line[^>]*class="${cls}"[^>]*/>`, "g"))].map((m) => {
    const w = m[0].match(/stroke-width="([^"]*)"/);
    return w ? w[1] : null;
  });
}

for (const name of ["qqq-iron-condor", "iron-condor"]) {
  test(`the ${name} chart draws every strike line twice as thick and the spot line thicker`, () => {
    const text = readFileSync(new URL(`${name}.otf.json`, exampleDir), "utf8");
    const { doc, svg } = chartOf(text);
    const distinct = new Set(
      doc.legs
        .filter((leg) => leg.type === "option" && typeof leg.strike === "number")
        .map((leg) => String(leg.strike)),
    );
    const strikes = strokeWidths(svg, "otf-strike");
    assert.equal(strikes.length, distinct.size,
      `expected one otf-strike line per distinct strike (${distinct.size}), found ${strikes.length}`);
    for (const w of strikes) {
      assert.equal(w, "2", `a strike line does not have stroke-width 2 (found ${w})`);
    }
    const spots = strokeWidths(svg, "otf-spot-line");
    assert.equal(spots.length, 1, `expected one otf-spot-line, found ${spots.length}`);
    assert.equal(spots[0], "3", `the spot line does not have stroke-width 3 (found ${spots[0]})`);
  });
}

test("the calendar spread chart uses the same line widths without a curve", () => {
  const text = readFileSync(new URL("calendar-spread.otf.json", exampleDir), "utf8");
  const doc = OTF.parse(text);
  const result = OTF.payoff(doc);
  assert.equal(result.drawable, false);
  const svg = OTF.renderSvg(doc, result);
  const strikes = strokeWidths(svg, "otf-strike");
  assert.ok(strikes.length >= 1, "no otf-strike line in the ruler chart");
  for (const w of strikes) {
    assert.equal(w, "2", `a strike line does not have stroke-width 2 (found ${w})`);
  }
  // The example carries no reference price, so no spot line sits on this
  // chart; any spot line the ruler chart does draw still has width 3.
  for (const w of strokeWidths(svg, "otf-spot-line")) {
    assert.equal(w, "3", `the spot line does not have stroke-width 3 (found ${w})`);
  }
});

test("the payoff path keeps stroke-width 2.5", () => {
  for (const name of ["qqq-iron-condor", "iron-condor", "covered-call", "es-short-strangle"]) {
    const { svg } = chartOf(readFileSync(new URL(`${name}.otf.json`, exampleDir), "utf8"));
    const m = svg.match(/<path class="otf-curve"[^>]*\/>/);
    assert.ok(m, `${name}: no payoff path`);
    assert.match(m[0], /stroke-width="2\.5"/, `${name}: the payoff path is not stroke-width 2.5`);
  }
});

// --- options -----------------------------------------------------------------------

test("width and height options set the viewBox", () => {
  const { doc } = chartOf(readFileSync(new URL("iron-condor.otf.json", exampleDir), "utf8"));
  const svg = OTF.renderSvg(doc, OTF.payoff(doc), { width: 1000, height: 500 });
  assert.ok(svg.includes('viewBox="0 0 1000 500"'));
});

test("the chart carries no fixed pixel size", () => {
  const { doc } = chartOf(readFileSync(new URL("iron-condor.otf.json", exampleDir), "utf8"));
  const svg = OTF.renderSvg(doc, OTF.payoff(doc));
  assert.ok(!/<svg[^>]*\swidth="/.test(svg));
});