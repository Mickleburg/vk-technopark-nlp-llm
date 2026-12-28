"""Воспроизводимое сравнение. Положительная метка означает известный риск в сценарии."""

import json
from pathlib import Path
from statistics import median

import pandas as pd
from sklearn.metrics import precision_recall_fscore_support

from audit import audit, SINGLE_LIMIT
from datasets import CASES, example

OUT = Path(__file__).parent / "results"
SEEDS = [42, 17, 81, 103, 206]


def save(file, result):
    (OUT / file).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


def compare(data):
    scores = []
    for method in ["pearson", "tree", "fixed", "qwen"]:
        y, pred = data["actual"], data[method]
        p, r, f, _ = precision_recall_fscore_support(y, pred, average="binary", zero_division=0)
        scores.append(dict(method=method, tp=int((y & pred).sum()), fp=int((~y & pred).sum()),
                           fn=int((y & ~pred).sum()), tn=int((~y & ~pred).sum()),
                           precision=p, recall=r, f1=f))
    return scores


def main():
    OUT.mkdir(exist_ok=True)
    records = []
    for seed in SEEDS:
        for case in CASES:
            frame, roles = example(case, seed)
            a = audit(frame, **roles)
            fixed = audit(frame, mode="fixed", **roles)
            if seed == SEEDS[0]:
                save(case + ".json", a)
            records.append(dict(case=case, seed=seed, actual=case not in {"clean", "strong"},
                pearson=max(r["corr"] for r in a["ranking"]) >= 0.8,
                tree=a["ranking"][0]["single"] >= SINGLE_LIMIT,
                fixed=fixed["risk"], qwen=a["risk"], base=a["baseline"], result=a["final"],
                delta=a["delta"], fixed_seconds=fixed["seconds"], seconds=a["seconds"],
                trials="|".join(s["feature"] or "split" for s in a["trace"]),
                fixed_trials="|".join(s["feature"] or "split" for s in fixed["trace"])))
            print(seed, case, a["risk"], round(a["delta"], 3), a["seconds"], flush=True)
        pd.DataFrame(records).to_csv(OUT / "trials.csv", index=False)

    df = pd.DataFrame(records)
    scores = compare(df)
    metrics = dict(scores=scores, runs=len(df), seconds=median(df.seconds),
                   fixed_seconds=median(df.fixed_seconds), plans_changed=int((df.trials != df.fixed_trials).sum()))
    save("metrics.json", metrics)
    print(metrics)


if __name__ == "__main__":
    df, roles = example("bank")
    report = audit(df, **roles)
    save("bank.json", report)
    print("bank", report["baseline"], report["final"], report["seconds"], flush=True)
    main()
