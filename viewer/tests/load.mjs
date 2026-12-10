import { readFileSync } from "node:fs";
import vm from "node:vm";

/**
 * Read viewer/index.html, run the <script id="otf-core"> block in a fresh
 * context and return the OTF object it defines.
 */
export function load() {
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const match = html.match(/<script id="otf-core">([\s\S]*?)<\/script>/);
  if (!match) {
    throw new Error('viewer/index.html has no <script id="otf-core"> block');
  }
  const sandbox = {};
  vm.createContext(sandbox);
  vm.runInContext(match[1], sandbox, { filename: "otf-core" });
  if (!sandbox.OTF || typeof sandbox.OTF.parse !== "function") {
    throw new Error("the otf-core block does not define OTF.parse");
  }
  return sandbox.OTF;
}

/** Return the raw text of the <script id="otf-core"> block. */
export function loadCoreText() {
  const html = readFileSync(new URL("../index.html", import.meta.url), "utf8");
  const match = html.match(/<script id="otf-core">([\s\S]*?)<\/script>/);
  if (!match) {
    throw new Error('viewer/index.html has no <script id="otf-core"> block');
  }
  return match[1];
}