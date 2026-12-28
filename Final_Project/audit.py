"""Агент проверяет риск завышенной ROC-AUC для бинарной классификации."""

from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupShuffleSplit, StratifiedKFold, train_test_split
from sklearn.preprocessing import OrdinalEncoder
from sklearn.tree import DecisionTreeClassifier

import planner

SEED = 42
SINGLE_LIMIT = 0.90
MIN_SINGLE = 0.75
DROP_LIMIT = 0.06
SPLIT_LIMIT = 0.08
SPLIT_NAMES = {"group": "Новые группы", "time": "Последние 25% по времени",
               "duplicates": "Дубликаты в одной группе", "cv": "Стратифицированная CV, 3 части"}


def split_plan(df, X, y, group, time):
    rows = np.arange(len(df))
    base = train_test_split(rows, test_size=0.25, stratify=y, random_state=SEED)
    common = None
    if time:
        date = df[time]
        if not pd.api.types.is_numeric_dtype(date):
            date = pd.to_datetime(date, errors="coerce", utc=True)
        if date.isna().any():
            raise ValueError("Для времени нужны даты без пропусков или числовая шкала.")
        boundary = date.sort_values().iloc[3*len(df)//4]
        # Одинаковые даты всегда остаются по одну сторону границы.
        other = [(rows[date < boundary], rows[date >= boundary])]
        kind = "time"
    elif group or X.duplicated().any():
        if group and df[group].isna().any():
            raise ValueError("Заполните пропуски в идентификаторе группы.")
        groups = df[group] if group else pd.util.hash_pandas_object(X, index=False)
        if groups.nunique() < 2:
            raise ValueError("Для разбиения нужно хотя бы две разные группы или строки.")
        kind = "group" if group else "duplicates"
        train, test = base
        common = float(groups.iloc[test].isin(groups.iloc[train]).mean())
        other = list(GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=SEED)
                     .split(X, y, groups))
    else:
        kind = "cv"
        other = list(StratifiedKFold(3, shuffle=True, random_state=SEED).split(X, y))

    for train, test in [base, *other]:
        if any(len(np.unique(y[part])) != 2 for part in (train, test)):
            raise ValueError("В одной из частей нет двух классов. Проверьте разбиение и размер данных.")
    return base, kind, other, common


def encode(X, indices):
    """Медианы и коды категорий определяем только по обучающим строкам."""
    train, test = (X.iloc[i] for i in indices)
    numeric = list(X.select_dtypes(include="number"))
    strings = [col for col in X if col not in numeric]
    a, b = pd.DataFrame(index=train.index), pd.DataFrame(index=test.index)
    if numeric:
        med = train[numeric].median().fillna(0)
        a[numeric], b[numeric] = train[numeric].fillna(med), test[numeric].fillna(med)
    if strings:
        enc = OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
        a[strings] = enc.fit_transform(train[strings].astype(str))
        b[strings] = enc.transform(test[strings].astype(str))
    return a[X.columns].to_numpy(dtype=float), b[X.columns].to_numpy(dtype=float)


def screen(X, y):
    """Для каждого столбца получаем корреляцию и AUC дерева на трёх внутренних фолдах."""
    folds = []
    for tr, va in StratifiedKFold(3, shuffle=True, random_state=SEED).split(X, y):
        a, b = encode(X, (tr, va))
        folds.append((a, b, y[tr], y[va]))
    rows = []
    for i, col in enumerate(X):
        scores = []
        for a, b, train_y, valid_y in folds:
            tree = DecisionTreeClassifier(max_depth=3, min_samples_leaf=5, random_state=SEED)
            tree.fit(a[:, [i]], train_y)
            scores.append(roc_auc_score(valid_y, tree.predict_proba(b[:, [i]])[:, 1]))
        corr = X[col].corr(pd.Series(y, index=X.index)) if (
            pd.api.types.is_numeric_dtype(X[col]) and X[col].nunique() > 1) else 0
        rows.append({"feature": col, "single": float(np.mean(scores)),
                     "corr": abs(float(corr)) if np.isfinite(corr) else 0.0})
    return sorted(rows, key=lambda row: -row["single"])


def audit_steps(df, target, group=None, time=None, mode="qwen"):
    """Отдаём результаты по мере обучения, чтобы их было видно в браузере."""
    start = perf_counter()
    df = df.reset_index(drop=True)
    roles = [c for c in (target, group, time) if c]
    if not target or not set(roles).issubset(df) or len(roles) != len(set(roles)):
        raise ValueError("Выберите существующие разные столбцы для цели и разбиения.")
    if group and time:
        raise ValueError("Выберите один способ проверки — по времени или по группам.")
    if mode not in ("qwen", "fixed"):
        raise ValueError("Неизвестный режим выбора экспериментов.")
    X = df.drop(columns=roles).replace([np.inf, -np.inf], np.nan)
    if not 1 <= X.shape[1] <= 60 or not 40 <= len(X) <= 20000:
        raise ValueError("Нужно от 40 до 20 000 строк и от 1 до 60 признаков.")
    if df[target].isna().any() or df[target].nunique() != 2 or df[target].value_counts().min() < 6:
        raise ValueError("Цель должна содержать два класса без пропусков, минимум 6 примеров каждого.")
    y = pd.factorize(df[target], sort=True)[0]
    base, kind, other, common = split_plan(df, X, y, group, time)
    tr, te = base
    ranking = screen(X.iloc[tr], y[tr])
    initial = [(tr, te, *encode(X, base))]
    alternative = [(a, b, *encode(X, (a, b))) for a, b in other]
    fits = 0

    def score(folds, remove=()):
        nonlocal fits
        cols = [i for i, col in enumerate(X) if col not in remove]
        if not cols:
            return 0.5  # Константный прогноз, когда удалены все столбцы.
        values = []
        for train, test, a, b in folds:
            clf = ExtraTreesClassifier(n_estimators=40, random_state=SEED, n_jobs=1)
            clf.fit(a[:, cols], y[train])
            fits += 1
            values.append(roc_auc_score(y[test], clf.predict_proba(b[:, cols])[:, 1]))
        return float(np.mean(values))

    baseline = score(initial)
    # Берём до трёх признаков из пяти. Первый и проверка разбиения обязательны.
    options = {r["feature"]: f"Remove {str(r['feature'])[:48]} (single AUC {r['single']:.3f})"
               for r in ranking[:5]}
    options[None] = "Revalidate: " + {"cv": "3-fold CV", "time": "future dates",
                                    "group": "new groups", "duplicates": "group duplicates"}[kind]
    trace, suspects = [], []
    history = [f"baseline {baseline:.3f}"]
    budget = min(4, len(options))
    yield {"baseline": baseline, "budget": budget, "kind": kind, "rows": len(df),
           "features": len(X.columns), "target": target}
    for step in range(budget):
        keys = list(options)
        priority = [r["feature"] for r in ranking[:3]
                    if r["single"] >= SINGLE_LIMIT and r["feature"] in options]
        if step == 0:
            action, source = keys[0], "top"
        elif None in options and step == budget - 1:
            action, source = None, "required"
        elif priority and len(priority) + int(None in options) >= budget - step:
            action, source = priority[0], "priority"
        elif len(keys) == 1 or mode == "fixed":
            action, source = keys[0], "fixed"
        else:
            action = keys[planner.choose(list(options.values()), history)]
            source = "qwen"
        allowed = list(options.values())
        desc = options.pop(action)
        if action is None:
            resplit = value = score(alternative)
            risk = kind != "cv" and baseline - value >= SPLIT_LIMIT
        else:
            value = score(initial, [action])
            single = next(r["single"] for r in ranking if r["feature"] == action)
            risk = single >= SINGLE_LIMIT or (single >= MIN_SINGLE and baseline - value >= DROP_LIMIT)
            if risk:
                suspects.append(action)
        history.append(f"{desc} -> {value:.3f}")
        trace.append({"source": source, "feature": action, "auc": value,
                      "delta": baseline - value, "flag": bool(risk), "choices": allowed})
        yield {"step": trace[-1]}

    # Пересчитываем совместный эффект. Разницы отдельных опытов не складываются.
    controlled = score(initial, suspects) if suspects else baseline
    joint = score(alternative, suspects) if suspects else resplit
    split_flag = kind != "cv" and max(baseline - resplit, controlled - joint) >= SPLIT_LIMIT
    final = joint if kind != "cv" else controlled
    yield dict(rows=len(df), features=len(X.columns), target=target, group=group, time=time,
                mode=mode, kind=kind, split=SPLIT_NAMES[kind], overlap=common, trace=trace,
                baseline=baseline, controlled=controlled, resplit=resplit, joint=joint,
                final=final, delta=baseline-final, suspects=suspects, ranking=ranking,
                risk=bool(suspects or split_flag), split_flag=bool(split_flag), fits=fits,
                seconds=round(perf_counter()-start, 3))


def audit(df, target, group=None, time=None, mode="qwen"):
    """Для тестов и пакетной оценки нужен только последний, полный отчёт."""
    for result in audit_steps(df, target, group, time, mode):
        if "final" in result:
            return result
