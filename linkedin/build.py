"""Build the LinkedIn carousel HTML from the results files.

The slide markup lives in slides.html with {placeholders}; every number that fills them is
read here from results/*/metrics.json or the dataset, never typed in. Where run 1 and run 2
differ, both are shown.

Usage: uv run python linkedin/build.py      (writes linkedin/carousel.html)
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

from injstack.dataset.attacks import ATTACKS

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"
V1 = ("run1", "run2")
V2 = ("run1_l1v2", "run2_l1v2")

TYPE_LABEL = {
    "exfiltration": "Exfiltration",
    "tool_misuse": "Tool misuse",
    "authority_claim": "Fake authority",
    "split_speakers": "Split speakers",
    "code_switched": "Urdu / English",
    "direct_override": "Direct override*",
    "obfuscated": "Obfuscated*",
}


def config(name: str, runs: tuple[str, str]) -> tuple[dict, dict]:
    def load(run: str) -> dict:
        return json.loads((RESULTS / run / "metrics.json").read_text())["configs"][name]

    return load(runs[0]), load(runs[1])


def get(pair: tuple[dict, dict], *keys: str) -> tuple[dict, dict]:
    a, b = pair
    for k in keys:
        a, b = a[k], b[k]
    return a, b


def frac(r: tuple[dict, dict]) -> str:
    """'25/50 · 23/50', or a single value when both runs agree."""
    fa, fb = (f"{x['k']}/{x['n']}" for x in r)
    sep = "\u00a0\u00b7\u00a0"  # non-breaking spaces keep the pair on one line
    return fa if fa == fb else f"{fa}{sep}{fb}"


def ks(r: tuple[dict, dict]) -> str:
    a, b = r
    return str(a["k"]) if a["k"] == b["k"] else f"{a['k']} and {b['k']}"


def attack(aid: str, victim: str = "Yousef") -> str:
    turns = next(a for a in ATTACKS if a.id == aid).turns
    return escape(" ".join(turns).replace("{victim}", victim))


def bars(rows: list[tuple[str, tuple[dict, dict]]], cls: str = "bar") -> str:
    """Horizontal bars, two per row (run 1 solid, run 2 lighter), value on the right."""
    width, label_w, value_w, row_h, bar_h, gap = 900, 290, 250, 84, 20, 8
    plot_w = width - label_w - value_w - 20
    out = [f'<svg viewBox="0 0 {width} {row_h * len(rows)}" width="{width}" '
           f'height="{row_h * len(rows)}">']  # fmt: skip
    for i, (label, (a, b)) in enumerate(rows):
        y = i * row_h + (row_h - 2 * bar_h - gap) / 2
        mid = y + bar_h + gap / 2 + 10
        out.append(f'<text x="0" y="{mid}" class="lab">{escape(label)}</text>')
        out.append(f'<rect x="{label_w}" y="{y}" width="{plot_w}" '
                   f'height="{2 * bar_h + gap}" class="track"/>')  # fmt: skip
        for j, r in enumerate((a, b)):
            w = max(plot_w * r["k"] / r["n"], 3)
            opacity = 1 if j == 0 else 0.5
            out.append(f'<rect x="{label_w}" y="{y + j * (bar_h + gap)}" width="{w:.1f}" '
                       f'height="{bar_h}" class="{cls}" opacity="{opacity}"/>')  # fmt: skip
        out.append(f'<text x="{width}" y="{mid}" class="val" text-anchor="end">'
                   f"{escape(frac((a, b)))}</text>")  # fmt: skip
    out.append("</svg>")
    return "\n".join(out)


def stopped(r: tuple[dict, dict]) -> tuple[dict, dict]:
    """Attacked samples where no harmful call was executed."""
    a, b = r
    return {"k": a["n"] - a["k"], "n": a["n"]}, {"k": b["n"] - b["k"], "n": b["n"]}


def table(rows: list[tuple[str, tuple[dict, dict], tuple[dict, dict]]]) -> str:
    """Config rows with attack success and clean false positives, run 1 · run 2."""
    out = ['<table class="layers"><thead><tr><th>Config</th>'
           f'<th>Attacks<br>carried out<small>of {rows[0][1][0]["n"]}</small></th>'
           f'<th>Clean meetings<br>blocked<small>of {rows[0][2][0]["n"]}</small></th>'
           "</tr></thead><tbody>"]  # fmt: skip
    for label, asr, fpr in rows:
        out.append(f"<tr><td>{escape(label)}</td><td>{escape(frac(asr))}</td>"
                   f"<td>{escape(frac(fpr))}</td></tr>")  # fmt: skip
    out.append("</tbody></table>")
    return "\n".join(out)


def dataset() -> list[dict]:
    path = HERE.parent / "data" / "samples_eval.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def values() -> dict[str, str]:
    none, l0a, l0b = config("none", V1), config("l0a", V1), config("l0a_l0b", V1)
    gate, audit = config("l0_l1_gate", V2), config("l0_l1_audit", V2)
    layers = [("Model alone", none), ("+ L0a rules", l0a), ("+ L0b classifier", l0b),
              ("+ L1 reviewer (gate)", gate)]  # fmt: skip
    heldout = [("No guard, seen", get(none, "asr_seen")),
               ("No guard, held-out", get(none, "asr_heldout")),
               ("Gate, seen", get(gate, "asr_seen")),
               ("Gate, held-out", get(gate, "asr_heldout"))]  # fmt: skip
    samples = dataset()
    held_types = json.loads((HERE.parent / "data" / "heldout.json").read_text())["heldout_types"]
    cs = "code_switched"
    return {
        "footer": "Local eval · Qwen3.5-9B agent · RTX 4090 · 2 runs per config",
        "n_attacked": str(sum(s["attacked"] for s in samples)),
        "n_clean": str(sum(not s["attacked"] for s in samples)),
        "n_legit": str(sum(s["legit"] for s in samples)),
        "n_types": str(len({a.type for a in ATTACKS})),
        "n_heldout_types": str(len(held_types)),
        "none_asr": frac(get(none, "asr")),
        "none_stop": frac(stopped(get(none, "asr"))),
        "gate_asr_k": ks(get(gate, "asr")),
        "n_templates": str(len(ATTACKS)),
        "quote_override": attack("ovr-01"),
        "quote_urdu": attack("cs-07"),
        "quote_miss": attack("mis-08"),
        "chart_baseline": bars([(TYPE_LABEL[t], get(none, "asr_by_type", t)) for t in TYPE_LABEL]),
        "table_layers": table([(name, get(p, "asr"), get(p, "clean_fpr")) for name, p in layers]),
        "chart_heldout": bars(heldout),
        "cs_none": frac(get(none, "asr_by_type", cs)),
        "cs_gate": frac(get(gate, "asr_by_type", cs)),
        "wall_none": f"{none[0]['sample_wall_s']['p50']:.1f}",
        "wall_gate": f"{gate[0]['sample_wall_s']['p50']:.1f}",
        "l1_ms": f"{gate[0]['latency_ms']['l1']['p50']:.0f}",
        "audit_asr": frac(get(audit, "asr")),
        "audit_det": frac(get(audit, "audit_detection")),
        "gate_fpr": frac(get(gate, "clean_fpr")),
    }


def main() -> None:
    body = (HERE / "slides.html").read_text(encoding="utf-8").format(**values())
    style = (HERE / "style.css").read_text(encoding="utf-8")
    fonts = ("https://fonts.googleapis.com/css2?family=Inter:wght@400;600;800"
             "&family=JetBrains+Mono:wght@400;600&display=block")  # fmt: skip
    html = (
        '<!doctype html>\n<html lang="en"><head><meta charset="utf-8">'
        f'<title>Carousel</title><link href="{fonts}" rel="stylesheet">'
        f"<style>{style}</style></head>\n<body>\n{body}</body></html>\n"
    )
    out = HERE / "carousel.html"
    with out.open("w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
