// Print every value of OTF.messages as a Markdown list, one item each,
// with each placeholder replaced by a realistic sample value.
// Generated output goes to viewer/tests/messages.md. Never edit that file
// by hand; change OTF.messages in viewer/index.html instead.
import { load } from "./load.mjs";

const samples = {
  token: "565X",
  what: "strike",
  key: "tp",
  value: "2.0",
  reason: "It says 'Unexpected token }'.",
};

const OTF = load();
const lines = Object.values(OTF.messages).map((text) =>
  text.replace(/\{(\w+)\}/g, (all, name) => {
    if (!(name in samples)) {
      throw new Error(`no sample value for the placeholder {${name}}`);
    }
    return samples[name];
  }),
);

for (const line of lines) {
  console.log(`- ${line}`);
}