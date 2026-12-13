"""Exercise the evaluation pipeline with synthetic inputs, no network and no model weights."""

import argparse
import csv
import io
import json
import math
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image, ImageFont

from eval import evaluate as ev


SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 80">'
       '<rect width="160" height="80" fill="#14329b"/></svg>')


class PipelineTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "results"
        self.items = [
            {"id": name, "image": "source.png", "W": 160, "H": 80, "category": "shape"}
            for name in ("rectangle", "forbidden", "missing")
        ]
        questions = [
            {"id": "q1", "dim": "attribute", "scored": True, "weight": 0.75,
             "q": "Is the rectangle blue?"},
            {"id": "q2", "dim": "layout", "scored": True, "weight": 0.25,
             "q": "Does the rectangle fill the canvas?"},
            {"id": "q3", "dim": "text", "scored": False, "weight": 0.0,
             "q": "Does the rectangle contain text?"},
        ]
        Image.new("RGB", (160, 80), (20, 50, 150)).save(self.root / "source.png")
        ev.write_json(self.root / "items.json", self.items)
        for item in self.items:
            ev.write_json(self.root / "rubrics" / (item["id"] + ".json"), {"questions": questions})
        ev.write_json(self.root / "baseline" / "leaderboard.json", {"board": []})
        package = patch.multiple(ev, PKG=self.root, FONTS=self.root / "fonts",
                                 FONT_KW={**ev.FONT_KW, "font_dirs": []})
        package.start()
        self.addCleanup(package.stop)

    def test_streamed_work(self):
        args = SimpleNamespace(out=self.out, ids="rectangle", limit=None, timeout=30,
                               base_url="https://model.invalid/v1", model="demo",
                               api_key_env="TEST_MODEL_KEY", tokens_param="max_tokens",
                               no_stream=False, workers=1)

        def reply(request, timeout):
            chunks = []
            for text, end in [(SVG[:-6], None), (SVG[-6:], "stop")]:
                choice = {"delta": {"content": text}, "finish_reason": end}
                chunks.append("data: " + json.dumps({"choices": [choice]}) + "\n\n")
            return io.BytesIO(("".join(chunks) + "data: [DONE]\n\n").encode())

        nonce = secrets.token_hex(24)
        with patch.dict(os.environ, {args.api_key_env: nonce}), \
                patch.object(ev.urllib.request, "urlopen", side_effect=reply) as requests:
            ev.step_work(args)
            ev.step_work(args)
        requests.assert_called_once()
        request = requests.call_args.args[0]
        self.assertEqual(request.get_header("Authorization"), "Bearer " + nonce)
        body = json.loads(request.data)
        self.assertEqual(request.full_url, args.base_url + "/chat/completions")
        text = ev.WORK_PROMPT.format(W=160, H=80, budget=64000)
        content = [ev.image_part(self.root / "source.png"), {"type": "text", "text": text}]
        self.assertEqual(body, {"model": args.model, "stream": True, "stream_options": {"include_usage": True},
                                "max_tokens": 64000, "messages": [{"role": "user", "content": content}]})
        for file in self.out.rglob("*.json"):
            data = file.read_text(encoding="utf-8")
            self.assertNotIn(args.base_url, data)
            self.assertNotIn(args.api_key_env, data)
            self.assertNotIn(nonce, data)
        work = self.out / "items" / "rectangle"
        self.assertEqual(ev.read_json(work / "work.json")["status"], "ok")
        self.assertEqual((work / "out.svg").read_text(encoding="utf-8"), SVG)

    def test_request_failure_keeps_credentials_private(self):
        nonce = secrets.token_hex(24)
        cfg = {"base_url": "https://model.invalid/v1", "model": "demo", "api_key_env": "TEST_MODEL_KEY"}
        message = cfg["base_url"] + " " + nonce
        with patch.dict(os.environ, {cfg["api_key_env"]: nonce}), \
                patch.object(ev, "_post", side_effect=ConnectionError(message)), \
                self.assertRaises(RuntimeError) as err:
            ev.chat(cfg, [], 64000, 30, retries=0)
        self.assertEqual(str(err.exception), "ConnectionError")
        with self.assertRaises(SystemExit):
            ev.validate_endpoint(cfg["base_url"] + "?token=" + nonce)

    def test_fixed_cli(self):
        commands = next(action for action in ev.build_parser()._actions
                        if isinstance(action, argparse._SubParsersAction)).choices
        self.assertEqual(set(commands), {"check", "work", "judge", "lpips", "similarity", "mse", "score"})
        self.assertEqual({a.dest for a in commands["work"]._actions},
                         {"help", "out", "limit", "ids", "base_url", "model", "api_key_env",
                          "tokens_param", "timeout", "workers", "no_stream"})

    def test_only_reuse_matching_runs(self):
        for metadata in ({}, {**ev.PROTOCOL, "benchmark": "other"},
                         {**ev.PROTOCOL, "prompt_sha256": ""}, {**ev.PROTOCOL, "work_tokens": 1}):
            ev.write_json(self.out / "run.json", metadata)
            with self.assertRaises(SystemExit):
                ev.require_standard_run(self.out)
        ev.write_json(self.out / "run.json", {**ev.PROTOCOL, "release": "previous"})
        ev.require_standard_run(self.out)
        ev.record_run(self.out, model="demo")
        updated = ev.read_json(self.out / "run.json")
        self.assertEqual(updated["benchmark"], ev.MANIFEST["name"])
        self.assertNotIn("release", updated)
        ev.require_standard_run(self.out)
        with patch.object(ev, "ROOT", self.root):
            for path in ev.MANIFEST["prompts"]:
                file = self.root / path
                file.parent.mkdir(exist_ok=True)
                file.write_text("changed", encoding="utf-8")
            with self.assertRaises(SystemExit):
                ev.check_prompts()

    def test_chat_judge_similarity_score(self):
        judges = {
            name: {"base_url": "https://judge.invalid/v1", "model": name,
                   "api_key_env": "TEST_JUDGE_KEY", "concurrency": 1}
            for name in ev.SEATS
        }
        config = self.root / "judges.json"
        ev.write_json(config, judges)
        args = SimpleNamespace(ids="", limit=None, out=self.out, judges=config, exclude_judge="",
                               base_url="https://model.invalid/v1", model="demo", timeout=30,
                               api_key_env="TEST_MODEL_KEY", tokens_param="max_completion_tokens",
                               no_stream=True, workers=1)
        for case, text in [("rectangle", SVG), ("forbidden", "<svg><image/></svg>"), ("missing", "no output")]:
            args.ids = case
            answer = {"choices": [{"message": {"content": text}, "finish_reason": "stop"}]}
            with patch.object(ev, "auth_headers", return_value={}), \
                    patch.object(ev, "_post", return_value=answer) as requests:
                ev.step_work(args)
                self.assertEqual(requests.call_args.args[2]["max_completion_tokens"], 64000)
                self.assertEqual(requests.call_count, 3 if case == "missing" else 1)
                ev.step_work(args)  # Resume a partial run, including the last retry.
                ev.step_work(args)
                self.assertEqual(requests.call_count, 4 if case == "missing" else 1)
        args.ids = ""
        self.assertTrue((self.out / "items" / "rectangle" / "render.png").is_file())

        def reply(request, timeout):
            body = json.loads(request.data)
            # Only one judge answers yes to q2.
            answers = {"q1": True, "q2": body["model"] == ev.SEATS[0], "q3": False}
            message = {"content": json.dumps({"answers": answers})}
            response = {"choices": [{"message": message, "finish_reason": "stop"}]}
            return io.BytesIO(json.dumps(response).encode())

        # Intercept the HTTP transport. The evaluator still builds four images,
        # serializes the judge request, parses the response and caches the vote.
        font = ImageFont.load_default()
        with patch.object(ev, "auth_headers", return_value={}), \
                patch.object(ev.ImageFont, "truetype", return_value=font), \
                patch.object(ev.urllib.request, "urlopen", side_effect=reply) as requests:
            ev.step_judge(args)
            ev.step_judge(args)  # Cached votes must not trigger another request.
        self.assertEqual(requests.call_count, 5)
        for call in requests.call_args_list:
            req = call.args[0]
            self.assertEqual(req.full_url, "https://judge.invalid/v1/chat/completions")
            parts = json.loads(req.data)["messages"][0]["content"]
            self.assertEqual([part["type"] for part in parts], ["image_url"] * 4 + ["text"])
            self.assertIn("Is the rectangle blue?", parts[-1]["text"])
            self.assertIn(SVG, parts[-1]["text"])

        def metrics(original, rendered, width, height):
            # S=76 crosses six LPIPS thresholds. MSE uses real rendered pixels.
            return -math.log(0.76), ev.mse_value(original, rendered, width, height)

        with patch.object(ev, "similarity_fn", return_value=metrics):
            ev.step_lpips(args)
        ev.step_score(args)
        result = ev.read_json(self.out / "result.json")
        valid, rejected, missing = result["per_item"]
        self.assertEqual(valid["judges"], 5)
        self.assertAlmostEqual(valid["picture"], 0.75 + 0.25 / 5)
        self.assertNotIn("text", valid["dims"])
        self.assertEqual((valid["lpips_grade"], valid["psnr_grade"]), (6, 9))
        expected = (40 + 25 * 6 / 9 + 25) / 100
        self.assertAlmostEqual(valid["total"], expected)
        self.assertEqual((rejected["status"], missing["status"]), ("violation", "no_svg"))
        self.assertEqual((rejected["total"], missing["total"]), (0, 0))
        self.assertEqual(result["board"]["gate_fails"], 2)
        self.assertEqual(result["board"]["incomplete"], 0)
        self.assertAlmostEqual(result["board"]["total"], expected / 3)
        with (self.out / "scores.csv").open(encoding="utf-8", newline="") as stream:
            self.assertEqual([r["id"] for r in csv.DictReader(stream)], [i["id"] for i in self.items])

    def test_missing_votes_and_thresholds(self):
        votes = [{"q1": True, "q2": True, "q3": False}] * 5
        item = self.items[0]
        work = {"status": "ok"}
        complete = ev.score_item(item, work, votes[:4], 5, 50, 0.01)
        self.assertFalse(complete["incomplete"])
        self.assertEqual((complete["lpips_grade"], complete["psnr_grade"]), (1, 7))
        incomplete = ev.score_item(item, work, votes[:3], 5, 100, 0.0)
        self.assertTrue(incomplete["incomplete"])
        self.assertEqual(incomplete["total"], 0)


if __name__ == "__main__":
    unittest.main()
