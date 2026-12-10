"""Print the viewer's test vectors, built from the examples with the reference tool.

Run from the repository root after changing the compact form or the examples:

    python viewer/tests/generate-vectors.py > viewer/tests/vectors.json

Each entry holds the canonical compact string of one example and the JSON
model that string must parse to.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

import otf  # noqa: E402


def vectors() -> list[dict]:
    out = []
    for path in sorted((ROOT / "examples").glob("*.otf.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        out.append(
            {
                "name": path.name.removesuffix(".otf.json"),
                "compact": otf.to_compact(doc),
                "core": otf.core(doc),
            }
        )
    return out


def render() -> str:
    return json.dumps(vectors(), indent=2)


if __name__ == "__main__":
    sys.stdout.write(render())
