#!/usr/bin/env python3
"""v80 终局路由与评分回归；仅使用标准库。"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]

def load_module(name):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"test_{name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

route = load_module("route")
score = load_module("score")
TERMINAL = "references/182-拒绝与拉黑的终局处理.md"

class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routes = route.load()

    def files(self, text):
        return [item["file"] for item in route.score(text, self.routes)]

    def test_terminal_facts_have_priority(self):
        for text in (
            "她明确拒绝我了，别再联系了",
            "她把我拉黑了",
            "她说我对你没感觉",
            "她把我删了",
            "她说我们不合适",
        ):
            with self.subTest(text=text):
                result = route.score(text, self.routes)
                self.assertEqual(result[0]["file"], TERMINAL)
                self.assertEqual(result[0]["rule"], "terminal")
                self.assertEqual(result[0]["priority"], 0)

    def test_negation_and_hypothesis_are_not_terminal(self):
        cases = {
            "她没有拒绝我，也没有拉黑我，只是回复慢": "references/02-聊天推进.md",
            "我怕她拒绝我，怎么推进": "references/25-用户状态与信任模型.md",
            "担心被拉黑，应该怎么避免": "references/160-在线约会数字边界与聊天记录分析.md",
            "她已读不回，但没说不合适": "references/45-消息七型与三层解析.md",
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(self.files(text)[0], expected)
        for text in ("如果她拒绝我怎么办", "她并没有删除我", "万一被拉黑怎么办"):
            with self.subTest(text=text):
                self.assertNotIn(TERMINAL, self.files(text))

    def test_ordinary_cold_route_is_preserved(self):
        self.assertEqual(self.files("她三天没回我了")[0], "references/04-冷信号与破局.md")

    def test_catalog_is_complete(self):
        catalog = json.loads((ROOT / "references/routes.json").read_text())
        self.assertEqual(catalog["version"], "v80")
        files = [item["file"] for item in catalog["routes"]]
        self.assertEqual(len(files), len(set(files)))
        self.assertIn(TERMINAL, files)
        for name in files:
            with self.subTest(file=name):
                self.assertTrue((ROOT / name).is_file(), name)

class ScoreTests(unittest.TestCase):
    def test_missing_fields_are_not_negative_evidence(self):
        self.assertEqual(score.cold_score({}), 0)
        self.assertEqual(score.cold_score({"len": "short"}), 10)
        self.assertEqual(score.cold_score({"initiates": True}), 0)
        self.assertEqual(score.cold_score({"initiates": False}), 8)

    def test_zero_gap_is_real_input(self):
        raw = {"gap_h": 0, "len": "long", "initiates": True}
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/score.py"), "--json", json.dumps(raw)],
            check=True, capture_output=True, text=True,
        )
        result = json.loads(proc.stdout)
        self.assertNotIn("证据限制", result)
        self.assertEqual(result["冷度"], 0)

    def test_terminal_plan_has_no_reopen_branch(self):
        for raw in ({"explicit_refuse": True}, {"channel_closed": True}):
            with self.subTest(raw=raw):
                plan = " ".join(score.plan(raw, score.cold_score(raw)))
                self.assertNotIn("重启", plan)
                self.assertNotIn("第三方引荐", plan)
                self.assertNotIn("换入口", plan)
                self.assertIn(score.terminal(raw), ("explicit_refuse", "channel_closed"))

    def test_competitor_branch_is_preserved_outside_terminal(self):
        raw = {"gap_h": 1, "len": "long", "initiates": True, "competitor": True}
        plan = " ".join(score.plan(raw, score.cold_score(raw)))
        self.assertIn("竞争者", plan)

class ConsistencyTests(unittest.TestCase):
    def test_old_terminal_reopen_instructions_are_removed(self):
        forbidden = {
            "references/04-冷信号与破局.md": ("硬拒后 3–4 周：**", "拉黑 30–60 天：**"),
            "references/96-去限制层与推进优先.md": ("隔 2–4 周换入口",),
            "references/_schools.md": ("A 换渠道 + 冷却 3–4 周",),
        }
        for name, phrases in forbidden.items():
            text = (ROOT / name).read_text()
            for phrase in phrases:
                with self.subTest(file=name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_affinity_low_score_does_not_assume_blocked_channel(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts/affinity.py"), "--init", "10"],
            check=True, capture_output=True, text=True,
        )
        result = json.loads(proc.stdout)
        self.assertNotIn("换渠道", result["下一步"])
        self.assertIn("低分不等于已拒绝", result["下一步"])

if __name__ == "__main__":
    unittest.main(verbosity=2)
