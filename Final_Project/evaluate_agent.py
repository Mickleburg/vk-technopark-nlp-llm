"""Воспроизводимое сравнение. Положительная метка означает известный риск в сценарии."""

import json
from pathlib import Path
from statistics import median

import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.inspection import permutation_importance
from sklearn.metrics import precision_recall_fscore_support

from audit import audit, encode, split_plan, DROP_LIMIT, SEED, SINGLE_LIMIT
from datasets import CASES, example

OUT = Path(__file__).parent / "results"
SEEDS = [42, 17, 81, 103, 206]


def save(file, result):
    (OUT / file).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


def permutation_drop(frame, target, group=None, time=None):
    """Та же модель и те же строки. Перемешиваем каждый столбец теста пять раз."""
    X = frame.drop(columns=[c for c in (target, group, time) if c])
    y = pd.factorize(frame[target], sort=True)[0]
    (train, test), *_ = split_plan(frame, X, y, group, time)
    a, b = encode(X, (train, test))
    model = ExtraTreesClassifier(n_estimators=40, random_state=SEED, n_jobs=1)
    model.fit(a, y[train])
    scores = permutation_importance(model, b, y[test], scoring="roc_auc",
                                    n_repeats=5, random_state=SEED, n_jobs=1)
    return float(scores.importances_mean.max())


def compare(data):
    scores = []
    for method in ["pearson", "tree", "permutation", "fixed", "qwen"]:
        y, pred = data["actual"], data[method]
        p, r, f, _ = precision_recall_fscore_support(y, pred, average="binary", zero_division=0)
        scores.append(dict(method=method, tp=int((y & pred).sum()), fp=int((~y & pred).sum()),
                           fn=int((y & ~pred).sum()), tn=int((~y & ~pred).sum()),
                           precision=p, recall=r, f1=f))
    return scores


def summarize(df):
    changed = sum(set(a.split("|")) != set(b.split("|"))
                  for a, b in zip(df.trials, df.fixed_trials))
    return dict(scores=compare(df), runs=len(df), seconds=median(df.seconds),
                fixed_seconds=median(df.fixed_seconds), plans_changed=int((df.trials != df.fixed_trials).sum()),
                feature_sets_changed=changed, decisions_changed=int((df.fixed != df.qwen).sum()))


def main():
    OUT.mkdir(exist_ok=True)
    records = []
    for seed in SEEDS:
        for case in CASES:
            frame, roles = example(case, seed)
            a = audit(frame, **roles)
            fixed = audit(frame, mode="fixed", **roles)
            drop = permutation_drop(frame, **roles)
            if seed == SEEDS[0]:
                save(case + ".json", a)
            records.append(dict(case=case, seed=seed, actual=case not in {"clean", "strong"},
                pearson=max(r["corr"] for r in a["ranking"]) >= 0.8,
                tree=a["ranking"][0]["single"] >= SINGLE_LIMIT,
                permutation=drop >= DROP_LIMIT, permutation_drop=drop,
                fixed=fixed["risk"], qwen=a["risk"], base=a["baseline"], result=a["final"],
                delta=a["delta"], fixed_seconds=fixed["seconds"], seconds=a["seconds"],
                trials="|".join(s["feature"] or "split" for s in a["trace"]),
                fixed_trials="|".join(s["feature"] or "split" for s in fixed["trace"])))
            print(seed, case, a["risk"], round(a["delta"], 3), a["seconds"], flush=True)
        pd.DataFrame(records).to_csv(OUT / "trials.csv", index=False)

    df = pd.DataFrame(records)
    metrics = summarize(df)
    save("metrics.json", metrics)
    print(metrics)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    df, roles = example("bank")
    report = audit(df, **roles)
    save("bank.json", report)
    print("bank", report["baseline"], report["final"], report["seconds"], flush=True)
    main()
