"""Generate review cards from frozen evidence without loading estimators."""

import json
from pathlib import Path

from .cpu_study import PLAN as CPU_PLAN
from .holdout import PLAN_HASH
from .research import Report


def cards(record: Report) -> str:
    if record["plan"] not in (PLAN_HASH, CPU_PLAN) or record["eligible"] is not False:
        raise ValueError("research only")
    lines = [
        f"## Seed {record['seed']} · {record['positives']} positives in {record['n']} evaluations",
        f"Dataset `{record['dataset']}` with {record['train_pos']} positives among {record['train']} training examples. Feature schema `{record['schema']}`.",
    ]
    for name, m in record["models"].items():
        v = m["selected"]
        lines.extend(
            [
                f"### {name} · {m['id'][:12]}",
                f"Parameters `{json.dumps(m['config'], sort_keys=True)}`",
                f"Sigmoid AP {m['fixed']['average_precision']:.4f}, Brier {m['fixed']['brier']:.4f}.",
                (
                    f"Threshold {v['threshold']:.5f}, reviews {v['tp'] + v['fp']}, recall {v['recall']:.3f}, FPR {v['fpr']:.3f}, modeled ₹{v['cost_minor'] / 100:.2f}. Operating limits met = {v['within_limits']}."
                    if v
                    else "No feasible cutoff."
                ),
                f"Withheld because {record['reason']}.",
            ]
        )
        if "artifact" in m:
            a = m["artifact"]
            lines.append(f"CPU booster {a['version']}, {a['size']} bytes, SHA-256 `{a['sha256']}`.")
        if v and not v["within_limits"]:
            reasons = []
            if v["tp"] + v["fp"] > 16:
                reasons.append("review volume above 16")
            if v["recall"] < 0.1:
                reasons.append("recall below 10%")
            if v["fpr"] > 0.1:
                reasons.append("false-positive rate above 10%")
            lines.append("Failed due to " + " and ".join(reasons) + ".")
    return "\n\n".join(lines)


if __name__ == "__main__":
    base = Path("docs/holdout-v1")
    print(
        "# Synthetic research cards\n\n[Shared intended use, periods, uncertainty and controls](model-governance.md). These cards prohibit financial use."
    )
    for path in sorted(base.glob("h64-*.json")):
        print("\n" + cards(json.loads(path.read_text())))
    print(
        "\n## Step 65 · CPU comparison v1\n\nSynthetic behavior-v1 only. See [CPU protocol](cpu-v1/protocol.md)."
    )
    for path in sorted(Path("docs/cpu-v1").glob("*.json")):
        print("\n" + cards(json.loads(path.read_text())))
