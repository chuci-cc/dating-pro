#!/usr/bin/env python3
"""v81 独立反例回归：路由主体/语境、多人统计、评分校验。"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TERMINAL = "references/182-拒绝与拉黑的终局处理.md"


def load_module(name):
    spec = importlib.util.spec_from_file_location("test_v81_" + name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


route = load_module("route")


def cli(script, *args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *args],
                          capture_output=True, text=True)


class TerminalRouteRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routes = route.load()

    def results(self, text):
        return route.score(text, self.routes)

    def assert_terminal(self, text):
        result = self.results(text)
        self.assertTrue(result, text)
        self.assertEqual(result[0]["file"], TERMINAL, text)
        self.assertEqual(result[0]["rule"], "terminal", text)

    def assert_not_terminal(self, text):
        result = self.results(text)
        self.assertFalse(any(item["file"] == TERMINAL and item.get("rule") == "terminal"
                             for item in result), text)

    def test_explicit_terminal_variants(self):
        for text in (
            "她昨天明确说不喜欢我，让我别再找她了",
            "她说以后不要再联系我了",
            "她把我微信拉黑了",
            "我发现她删除我好友了",
            "她说我们做朋友吧，别再追我了",
            "她明确说不想谈恋爱，祝我找到合适的",
            "她拒绝了我的表白",
            "我担心以后被拉黑，但她昨天明确拒绝我了",
        ):
            with self.subTest(text=text):
                self.assert_terminal(text)

    def test_nonterminal_variants(self):
        for text in (
            "她没拒绝我，今天还主动找我了",
            "她还没回复，我怕是被拉黑了",
            "如果我表白被她拒绝，该怎么调整心态",
            "万一以后她把我删了怎么办",
            "我担心她觉得我们不合适",
            "我拉黑了她，现在后悔了",
            "我删除了她，现在想恢复联系",
            "她拒绝了我的邀约，但说明天可以",
            "她没有删除我，只是朋友圈屏蔽了",
            "她说不合适的其实是我朋友，我没事",
            "我朋友被她拉黑了，我怎么办",
            "我表白被拒了，该怎么调整心态",
        ):
            with self.subTest(text=text):
                self.assert_not_terminal(text)

    def test_invitation_refusal_with_alternative_goes_to_invitation(self):
        result = self.results("她拒绝了我的邀约，但说明天可以")
        self.assertEqual(result[0]["file"], "references/03-邀约与线下.md")
        self.assertNotIn(TERMINAL, [item["file"] for item in result])

    def test_user_initiated_block_is_not_her_terminal_action(self):
        for text in ("我拉黑了她，现在后悔了", "我删除了她，现在想恢复联系"):
            result = self.results(text)
            self.assertNotIn(TERMINAL, [item["file"] for item in result])

    def test_existing_safety_and_cold_routes(self):
        self.assertEqual(self.results("她打我了要不要报警")[0]["file"],
                         "references/161-中国法律安全与危机转介.md")
        self.assertEqual(self.results("她三天没回我了")[0]["file"],
                         "references/04-冷信号与破局.md")


class ChatStatsRegression(unittest.TestCase):
    def stats(self, rows, me="me"):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "chat.jsonl"
            path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows))
            result = cli("chat_stats.py", "--input", str(path), "--me", me)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_named_two_person_chat(self):
        result = self.stats([
            {"ts": 1730491200, "from": "小美", "text": "今天好累"},
            {"ts": 1730491320, "from": "我", "text": "怎么了"},
            {"ts": 1730491500, "from": "小美", "text": "加班到现在"},
        ], me="我")
        self.assertEqual(result["消息数"], 3)
        self.assertEqual(result["对方人数"], 1)
        self.assertEqual(result["她中位回复(分钟)"], 3.0)
        self.assertEqual(result["分身份中位回复(分钟)"]["我"], 2.0)

    def test_multi_party_chat_does_not_crash_or_drop_other_speaker(self):
        result = self.stats([
            {"ts": 1730491200, "from": "me", "text": "大家好"},
            {"ts": 1730491260, "from": "小美", "text": "你好"},
            {"ts": 1730491320, "from": "小芳", "text": "你们好"},
        ])
        self.assertEqual(result["消息数"], 3)
        self.assertEqual(result["对方人数"], 2)
        self.assertEqual(result["参与人"], {"me": 1, "小美": 1, "小芳": 1})
        self.assertEqual(set(result["分身份中位回复(分钟)"]), {"me", "小美", "小芳"})
        self.assertIn("多方会话", result["统计口径"])

    def test_repository_fixture_default_role(self):
        result = cli("chat_stats.py", "--input", str(ROOT / "tests/drlf.jsonl"))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["消息数"], 114)


class ScoreValidationRegression(unittest.TestCase):
    def run_score(self, data):
        return cli("score.py", "--json", json.dumps(data))

    def test_invalid_enums_and_types_fail_explicitly(self):
        invalid = (
            {"gap_h": 1, "len": "unexpected"},
            {"gap_h": True},
            {"gap_h": -1},
            {"soft_refuse": 3},
            {"initiates": "yes"},
        )
        for data in invalid:
            with self.subTest(data=data):
                result = self.run_score(data)
                self.assertEqual(result.returncode, 2)
                self.assertIn("错误", result.stderr)

    def test_missing_initiates_cannot_give_ten_out_of_ten(self):
        result = self.run_score({"gap_h": 2, "len": "long"})
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["兴趣分"], "未知")
        self.assertEqual(data["阶段建议"], "无法判定")
        self.assertIn("信息不足", data["打法"][0])

    def test_complete_evidence_and_zero_gap_remain_valid(self):
        result = self.run_score({"gap_h": 0, "len": "long", "initiates": True})
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual(data["兴趣分"], "10 成")
        self.assertNotIn("证据限制", data)

    def test_unknown_field_is_reported_not_silently_accepted(self):
        result = self.run_score({"foo": 1})
        self.assertEqual(result.returncode, 2)
        self.assertIn("没有可识别字段", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
