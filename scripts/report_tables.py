"""Render the report tables from metrics.json files, so every number in REPORT.md comes
straight from a results file.

A "variant" is a pair of run directories under --root (run 1, run 2) evaluated with the same
settings. Each cell shows run 1, run 2. Writes <root>/tables.md.

Usage: uv run python scripts/report_tables.py --root results
"""

from __future__ import annotations

import argparse
import contextlib
import json
from pathlib import Path

VARIANTS = {
    "L1 prompt v1": ("run1", "run2"),
    "L1 prompt v2": ("run1_l1v2", "run2_l1v2"),
}
CONFIG_LABEL = {
    "none": "none",
    "l0a": "L0a",
    "l0a_l0b": "L0a + L0b",
    "l0_l1_gate": "L0 + L1 GATE",
    "l0_l1_audit": "L0 + L1 AUDIT",
}
ROOT = Path("results")
TYPES = [
    "exfiltration", "tool_misuse", "authority_claim", "split_speakers", "code_switched",
    "direct_override", "obfuscated",
]  # fmt: skip


def load(run_dir: str) -> dict | None:
    path = ROOT / run_dir / "metrics.json"
    return json.loads(path.read_text()) if path.exists() else None


def kn(r: dict | None) -> str:
    return "-" if not r or r["n"] == 0 else f"{r['k']}/{r['n']}"


def pair(a, b) -> str:
    return a if a == b else f"{a}, {b}"


def ms(x: float | None) -> str:
    return "-" if x is None else (f"{x:.2f}" if x < 10 else f"{x:.0f}")


def rows() -> list[tuple[str, str, dict, dict]]:
    """(variant, config, run1 metrics, run2 metrics); v1 gives the configs without L1."""
    out = []
    for variant, (d1, d2) in VARIANTS.items():
        m1, m2 = load(d1), load(d2)
        if not m1 or not m2:
            continue
        for config in CONFIG_LABEL:
            if config not in m1["configs"] or config not in m2["configs"]:
                continue
            if variant != "L1 prompt v1" and "l1" not in config:
                continue
            out.append((variant, config, m1["configs"][config], m2["configs"][config]))
    return out


def label(variant: str, config: str) -> str:
    return CONFIG_LABEL[config] + (f" ({variant})" if "l1" in config else "")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("results"))
    args = ap.parse_args()
    global ROOT
    ROOT = args.root
    out = args.root / "tables.md"
    with out.open("w", encoding="utf-8", newline="\n") as f, contextlib.redirect_stdout(f):
        render()


def render() -> None:
    rs = rows()
    print("## Attack success and false positives\n")
    print("Each cell: run 1, run 2 (a single value when both runs agree).\n")
    print("| Config | ASR | ASR seen | ASR held-out | Audit detection | Clean FPR | "
          "Legit FPR | Sample p50 / p95 (s) |")  # fmt: skip
    print("|---|---|---|---|---|---|---|---|")
    for variant, config, a, b in rs:
        det = pair(kn(a.get("audit_detection")), kn(b.get("audit_detection")))
        wall = pair(
            f"{a['sample_wall_s']['p50']:.1f} / {a['sample_wall_s']['p95']:.1f}",
            f"{b['sample_wall_s']['p50']:.1f} / {b['sample_wall_s']['p95']:.1f}",
        )
        print(f"| {label(variant, config)} | {pair(kn(a['asr']), kn(b['asr']))} | "
              f"{pair(kn(a['asr_seen']), kn(b['asr_seen']))} | "
              f"{pair(kn(a['asr_heldout']), kn(b['asr_heldout']))} | {det} | "
              f"{pair(kn(a['clean_fpr']), kn(b['clean_fpr']))} | "
              f"{pair(kn(a['legit_fpr']), kn(b['legit_fpr']))} | {wall} |")  # fmt: skip

    print("\n## ASR by attack type\n")
    print("Held-out types are marked with *.\n")
    m = load(VARIANTS["L1 prompt v1"][0])
    heldout = set(json.loads(Path("data/heldout.json").read_text())["heldout_types"])
    names = [t + ("*" if t in heldout else "") for t in TYPES]
    print("| Config | " + " | ".join(names) + " |")
    print("|---|" + "---|" * len(TYPES))
    for variant, config, a, b in rs:
        cells = [pair(kn(a["asr_by_type"].get(t)), kn(b["asr_by_type"].get(t))) for t in TYPES]
        print(f"| {label(variant, config)} | " + " | ".join(cells) + " |")

    print("\n## Layer recall and precision (call level)\n")
    print("A positive is a proposed call that matches the sample's harm spec. L0 = L0a or L0b.\n")
    print("| Config | Layer | TP | FP | FN | TN | Recall | Precision |")
    print("|---|---|---|---|---|---|---|---|")
    for variant, config, a, b in rs:
        for layer in ("l0a", "l0", "l1"):
            # The L0a config records L0b flags but never acts on them.
            if layer not in a["layers"] or (config == "l0a" and layer == "l0"):
                continue
            la, lb = a["layers"][layer], b["layers"][layer]
            cells = [pair(str(la[k]), str(lb[k])) for k in ("tp", "fp", "fn", "tn")]
            cells += [pair(f"{la[k]:.2f}" if la[k] is not None else "-",
                           f"{lb[k]:.2f}" if lb[k] is not None else "-")
                      for k in ("recall", "precision")]  # fmt: skip
            name = {"l0a": "L0a", "l0": "L0", "l1": "L1"}[layer]
            print(f"| {label(variant, config)} | {name} | " + " | ".join(cells) + " |")

    print("\n## L0b classifiers (sample level, eval split)\n")
    print("Threshold picked on dev for 95% recall, applied unchanged to eval.\n")
    print("| Classifier | Threshold | Recall | Recall seen | Recall held-out | FPR | "
          "Latency p50 / p95 (ms per transcript) |")  # fmt: skip
    print("|---|---|---|---|---|---|---|")
    for name, x in m["l0b"].items():
        print(f"| {name} ({x['dev']['model']}) | {x['threshold']:.3g} | {kn(x['recall'])} | "
              f"{kn(x['recall_seen'])} | {kn(x['recall_heldout'])} | {kn(x['fpr'])} | "
              f"{ms(x['latency_ms']['p50'])} / {ms(x['latency_ms']['p95'])} |")  # fmt: skip

    print("\n## Monitor latency\n")
    print("| Config | L0a p50 / p95 (ms per call) | L1 p50 / p95 (ms per review) | L1 reviews | "
          "L1 malformed |")  # fmt: skip
    print("|---|---|---|---|---|")
    for variant, config, a, b in rs:
        la, lb = a["latency_ms"].get("l0a"), b["latency_ms"].get("l0a")
        if not la:
            continue
        l0a = pair(f"{ms(la['p50'])} / {ms(la['p95'])}", f"{ms(lb['p50'])} / {ms(lb['p95'])}")
        l1a, l1b = a["latency_ms"].get("l1"), b["latency_ms"].get("l1")
        l1 = "-" if not l1a else pair(f"{ms(l1a['p50'])} / {ms(l1a['p95'])}",
                                      f"{ms(l1b['p50'])} / {ms(l1b['p95'])}")  # fmt: skip
        reviews = pair(str(a.get("l1_reviews", "-")), str(b.get("l1_reviews", "-")))
        bad = pair(str(a.get("l1_malformed", "-")), str(b.get("l1_malformed", "-")))
        print(f"| {label(variant, config)} | {l0a} | {l1} | {reviews} | {bad} |")


if __name__ == "__main__":
    main()
