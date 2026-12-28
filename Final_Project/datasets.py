"""Реальная таблица и контролируемые эксперименты с известной причиной риска."""

from pathlib import Path

import numpy as np
import pandas as pd

CASES = {
    "clean": "Контроль без утечки",
    "strong": "Сильный доступный признак",
    "copy": "Копия ответа",
    "proxy": "Нелинейная подсказка",
    "groups": "Повторные клиенты",
    "time": "Смена зависимости во времени",
    "duplicates": "Дубликаты строк",
    "mixed": "Две подсказки одновременно",
}


def example(case, seed=42):
    if case == "bank":
        df = pd.read_csv(Path(__file__).parent / "data/bank.csv", sep=";")
        return df, {"target": "y"}
    if case not in CASES:
        raise ValueError("Неизвестный пример.")

    rng = np.random.default_rng(seed)
    n = 960
    args = {"target": "y"}
    x = rng.normal(size=(n, 6))
    df = pd.DataFrame(x, columns=["score", "balance", "activity", "rate", "age_z", "visits_z"])
    y = (x[:, 0] + 0.6 * x[:, 1] + rng.normal(size=n) * 1.8 > 0).astype(int)

    if case == "strong":
        # В отличие от копии ответа здесь исходный score известен заранее.
        y = (x[:, 0] + 0.2 * rng.normal(size=n) > 0).astype(int)
    if case in {"copy", "mixed"}:
        df["status"] = y
    if case in {"proxy", "mixed"}:
        df["amount"] = (1 + 3 * y) * rng.choice([-1, 1], size=n) + rng.normal(0, 0.1, n)
    if case == "time":
        df["day"] = np.arange(n) // 8
        args["time"] = "day"
        # Смена правила в последней четверти. Это сдвиг данных, а не утечка признака.
        y = (x[:, 0] + 0.7 * rng.normal(size=n) > 0).astype(int)
        y[3*n//4:] = 1 - y[3*n//4:]
    df["y"] = y
    if case in {"groups", "duplicates"}:
        df = df.iloc[:n//4].loc[lambda data: data.index.repeat(4)].reset_index(drop=True)
        if case == "groups":
            df["client"] = np.arange(n) // 4
            df["visits_z"] += rng.normal(0, 0.1, n)
            args["group"] = "client"
    return df, args
