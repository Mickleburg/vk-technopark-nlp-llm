"""Проверки на искусственных таблицах и реальном примере UCI."""

import io
import json
import unittest
from unittest.mock import patch

import pandas as pd

from app import app
from audit import audit, split_plan
from datasets import example
from evaluate_agent import permutation_drop, summarize


def check(case):
    df, args = example(case)
    return audit(df, mode="fixed", **args)


class AuditTests(unittest.TestCase):
    def test_permutation(self):
        table, roles = example("copy")
        # Перемешивание копии ответа должно снижать качество уже обученной модели.
        self.assertGreater(permutation_drop(table, **roles), 0.1)

    def test_evaluation_counts_tables_not_steps(self):
        frame = pd.DataFrame({
            "actual": [True, False, True], "pearson": [False]*3, "tree": [True]*3,
            "fixed": [True, True, False], "qwen": [True, True, True],
            "permutation": [True, False, False],
            "trials": ["a|b|split", "a|c|split", "a|b|split"],
            "fixed_trials": ["a|b|split", "a|b|split", "b|a|split"],
            "seconds": [1, 3, 5], "fixed_seconds": [1, 2, 3],
        })
        result = summarize(frame)
        self.assertEqual(result["plans_changed"], 2)
        self.assertEqual(result["feature_sets_changed"], 1)
        self.assertEqual(result["decisions_changed"], 1)
        f1 = {row["method"]: row["f1"] for row in result["scores"]}
        self.assertAlmostEqual(f1["qwen"], 0.8)
        self.assertAlmostEqual(f1["permutation"], 2/3)

    def test_browser_stream(self):
        response = app.test_client().post(
            "/audit", data={"case": "groups", "mode": "fixed"},
            headers={"Accept": "application/x-ndjson"})
        events = [json.loads(line) for line in response.data.splitlines()]
        self.assertEqual(len(events), events[0]["budget"] + 2)
        self.assertEqual(events[0]["baseline"], events[-1]["baseline"])
        self.assertEqual([e["step"] for e in events[1:-1]], events[-1]["trace"])
        self.assertTrue(events[-1]["split_flag"])

    def test_browser_error(self):
        bad = io.BytesIO(b"x,y\n" + b"1,0\n" * 50)
        response = app.test_client().post(
            "/audit", data={"file": (bad, "a.csv"), "case": "custom", "target": "y"},
            headers={"Accept": "application/x-ndjson"})
        self.assertIn("два класса", json.loads(response.data)["error"])

    def test_bank(self):
        report = check("bank")
        self.assertEqual(report["suspects"], ["duration"])
        self.assertAlmostEqual(report["delta"], 0.1693, places=3)
        self.assertEqual(report["kind"], "cv")

    def test_two_proxies_and_feedback(self):
        df, args = example("mixed")
        seen = []

        def last(options, history):
            seen.append(list(history))
            return len(options) - 1

        with patch("planner.choose", side_effect=last):
            report = audit(df, **args)
        self.assertGreater(len(seen[-1]), len(seen[0]))
        self.assertEqual(set(report["suspects"]), {"amount", "status"})
        self.assertGreater(report["delta"], 0.2)
        for step in report["trace"]:
            if step["feature"] in report["suspects"]:
                self.assertAlmostEqual(step["delta"], 0, places=4)

    def test_controls(self):
        self.assertFalse(check("clean")["risk"])
        self.assertTrue(check("strong")["risk"])  # Известная ложная тревога.

    def test_group_disjoint(self):
        df, args = example("groups")
        _, kind, folds, common = split_plan(df, df.drop(columns=["y", "client"]),
                                           df.y.to_numpy(), args["group"], None)
        tr, te = folds[0]
        self.assertEqual(kind, "group")
        self.assertFalse(set(df.client.iloc[tr]) & set(df.client.iloc[te]))
        self.assertEqual(common, 228 / 240)
        self.assertTrue(check("groups")["split_flag"])
        self.assertEqual(check("duplicates")["kind"], "duplicates")

    def test_time_ties(self):
        df, _ = example("time")
        _, _, folds, _ = split_plan(df, df[["score"]], df.y.to_numpy(), None, "day")
        tr, te = folds[0]
        self.assertLess(df.day.iloc[tr].max(), df.day.iloc[te].min())
        self.assertTrue(check("time")["split_flag"])
        df.loc[te, "y"] = 1
        with self.assertRaisesRegex(ValueError, "двух классов"):
            audit(df, "y", time="day")

    def test_invalid_target(self):
        df, _ = example("clean")
        for bad in (1, [1, 2, 3] * 320, [None, 0, 1] * 320):
            with self.assertRaises(ValueError):
                audit(df.assign(y=bad), "y")
        with self.assertRaises(ValueError):
            audit(df, "y", group="y")

    def test_csv_and_single_feature(self):
        client = app.test_client()
        data = pd.DataFrame({"letter": ["a", "b"]*60, "y": [1, 0]*60})
        f = io.BytesIO(data.to_csv(index=False, sep=";").encode())
        resp = client.post("/audit", data={"file": (f, "a.csv"), "case": "custom",
                                           "target": "y", "mode": "fixed"})
        # Вторая группа содержит только один класс. AUC не определена.
        self.assertEqual(resp.status_code, 400)
        data["letter"] = range(120)
        f = io.BytesIO(data.to_csv(index=False).encode())
        resp = client.post("/audit", data={"file": (f, "a.csv"), "case": "custom",
                                           "target": "y", "mode": "fixed"})
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json["trace"][0]["auc"], 0.5)


if __name__ == "__main__":
    unittest.main()
