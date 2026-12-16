"""Resource isolation, integrity and source distribution tests."""
import base64
import hashlib
import json
import re
import tempfile
import unittest
import zipfile
from xml.etree import ElementTree as ET
from pathlib import Path
from unittest.mock import patch

from tools import package_source, prepare_data

MODELS = ("GPT-6.2-Astra", "Gemini-4-Carbon", "Unlimited-SVG", "Claude-Opus-5-5",
          "Qwen4-Max", "GLM-5.4", "Kimi-K3.1-Pro", "DeepSeek-V4.1-Flash")
SVG = "{http://www.w3.org/2000/svg}"
BADGES = {
    "code": "github.com/ernie-research/Unlimited-SVG-Bench",
    "dataset": "huggingface.co/datasets/ernie-research/Unlimited-SVG-Bench",
    "paper": "arxiv.org/pdf/2612.24780",
    "model-code": "github.com/baidu/Unlimited-SVG",
    "model": "huggingface.co/baidu/Unlimited-SVG",
    "modelscope": "modelscope.cn/models/baidu/Unlimited-SVG",
    "blog": "unlimited-svg.github.io/",
    "twitter": "x.com/Baidu_Inc",
}


class DistributionTest(unittest.TestCase):
    def parse_svg(self, content):
        root = ET.fromstring(content)
        self.assertEqual(root.tag, SVG + "svg")
        ids = [e.get("id") for e in root.iter() if "id" in e.attrib]
        self.assertEqual(len(ids), len(set(ids)), "Duplicate SVG IDs")
        return root

    def test_readme_charts_match_manifest_and_leaderboard(self):
        files = package_source.collect()
        expected = set(json.loads(files["manifest.json"])["counts"]["category"])
        for doc, suffix in (("README.md", ""), ("README.zh-CN.md", "-zh")):
            text = files[doc].decode()
            path = f"docs/assets/overview{suffix}.svg"
            self.assertEqual(text.count(f'src="{path}"'), 1)
            overview = self.parse_svg(files[path])
            groups = overview.find(".//{*}g[@id='categories']")
            chart = overview.find(".//{*}g[@id='scores']")
            self.assertIsNotNone(groups)
            self.assertIsNotNone(chart)
            labels = [node.get("id").removeprefix("category-") for node in groups.iter()
                      if node.get("id", "").startswith("category-")]
            self.assertCountEqual(labels, expected)

            desc = overview.findtext(SVG + "desc", "")
            bars = [node.get("id") for node in chart.iter()
                    if re.fullmatch(r"(visual|lpips|psnr)-[0-9]+", node.get("id", ""))]
            rows = [line for line in text.splitlines() if re.match(r"^[|] [0-9]+ [|] ", line)]
            self.assertCountEqual([row.split("|")[2].strip() for row in rows], MODELS)
            self.assertCountEqual(bars, [f"{metric}-{rank}" for metric in ("visual", "lpips", "psnr")
                                         for rank in range(1, len(rows) + 1)])
            for row in rows:
                rank, model, total, _, visual, lpips, psnr = (
                    cell.strip() for cell in row.replace("**", "").strip("|").split("|"))
                self.assertIn(f"{rank}. {model} {total} ({visual}, {lpips}, {psnr})", desc)

    def test_only_selected_and_verified_assets_are_copied(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "source", Path(tmp) / "data"
            src.mkdir()
            (src / "items.json").write_bytes(b"[]")
            (src / "local.json").write_text("private", encoding="utf-8")
            manifest = {"files": {"items.json": hashlib.sha256(b"[]").hexdigest()},
                        "optional_files": {}}
            prepare_data.prepare(src, dst, manifest)
            self.assertEqual([f.name for f in dst.iterdir()], ["items.json"])
            with self.assertRaises(ValueError):
                prepare_data.prepare(src, dst, manifest)
            (src / "items.json").write_bytes(b"[1]")
            invalid = Path(tmp) / "invalid"
            with self.assertRaises(ValueError):
                prepare_data.prepare(src, invalid, manifest)
            self.assertFalse(invalid.exists())

    def test_release_filter(self):
        for sample in ("step" + str(42), "https://" + "unlisted.invalid/v1",
                       "Bearer " + "x" * 16, "api_key" + ' = "' + "x" * 16 + '"'):
            with self.assertRaises(ValueError):
                package_source.validate_text("sample", sample.encode())

    def test_showcase_links_are_scoped_to_exact_files_and_urls(self):
        for url in package_source.SHOWCASE_URLS:
            tag = f'<a href="{url}">Example</a>'.encode()
            for name in ("README.md", "README.zh-CN.md", "docs/ASSETS.md", "examples/compare.html"):
                package_source.validate_text(name, tag)
            with self.assertRaises(ValueError):
                package_source.validate_text("eval/evaluate.py", tag)
            for suffix in ("/extra", "?token=private", "#other"):
                with self.assertRaises(ValueError):
                    package_source.validate_text("README.md", (url + suffix).encode())

    def test_news_and_release_badges(self):
        files = package_source.collect()
        for doc, heading in (("README.md", "News"), ("README.zh-CN.md", "最新动态")):
            text = files[doc].decode()
            self.assertIn(f'## {heading}\n', text)
            self.assertIn(f'href="#{heading.lower()}"', text)
            news = text.split(f"## {heading}\n", 1)[1].split("\n## ", 1)[0]
            self.assertIn("](https://" + "huggingface.co/spaces/akhaliq/Unlimited-SVG-ZeroGPU)", news)
            header = text.split("</h1>", 1)[1].split("</p>", 1)[0]
            rows = header.split("<br />")
            self.assertEqual([row.count("-badge.svg") for row in rows], [4, 4])
            for badge, target in BADGES.items():
                url = "https://" + target
                if badge != "twitter":
                    self.assertIn(f"]({url})", news)
                path = f"docs/assets/{badge}-badge.svg"
                self.parse_svg(files[path])
                self.assertEqual(text.count(f'<a href="{url}"><img src="{path}"'), 1)
                with self.assertRaises(ValueError):
                    package_source.validate_text(doc, (url + "?message=extra").encode())
                if url not in package_source.SHOWCASE_URLS:
                    with self.assertRaises(ValueError):
                        package_source.validate_text("examples/compare.html", url.encode())

    def test_report_citation(self):
        files = package_source.collect()
        citations = []
        for doc, heading in (("README.md", "Citation"), ("README.zh-CN.md", "引用")):
            text = files[doc].decode()
            self.assertIn(f'href="#{heading.lower()}"', text)
            section = text.split(f"## {heading}\n", 1)[1]
            bibtex = section.split("```bibtex\n", 1)[1].split("```", 1)[0]
            self.assertIn("eprint={2612.24780}", bibtex)
            self.assertIn("url={https://" + "arxiv.org/abs/2612.24780}", bibtex)
            citations.append(bibtex)
        self.assertEqual(*citations)

    def test_unverified_brand_image_is_rejected(self):
        name = "docs/assets/logo.png"
        with patch.dict(package_source.BINARY_SHA256, {name: "0" * 64}):
            with self.assertRaisesRegex(ValueError, "Changed README image"):
                package_source.collect()

    def check_comparison_svg(self, files, case, path):
        svg = self.parse_svg(files[path])
        images = list(svg.iter(SVG + "image"))
        self.assertEqual(len(images), 1)
        url = images[0].get("href") or images[0].get("{http://www.w3.org/1999/xlink}href", "")
        header, _, data = url.partition(",")
        self.assertEqual(header, "data:image/jpeg;base64")
        ref = f'docs/assets/{case["id"]}-ref.jpg'
        self.assertEqual(case["input"], "../" + ref)
        self.assertEqual(base64.b64decode(data, validate=True), files[ref])

        title = svg.find(".//{*}g[@id='case-title']")
        self.assertIsNotNone(title)
        shapes = {SVG + t for t in ("path", "circle", "polygon", "polyline", "line", "ellipse")}
        self.assertTrue(any(e.tag in shapes for e in title.iter()))
        ranks = [g for g in svg.iter(SVG + "g") if re.fullmatch(r"rank-[0-9]+", g.get("id", ""))]
        self.assertEqual([g.get("id") for g in ranks], [f"rank-{n}" for n in range(1, 9)])
        for group, row in zip(ranks, case["renders"]):
            self.assertEqual(group.get("data-model"), row["model"])
            self.assertEqual(float(group.attrib["data-score"]), float(row["total"]))
            self.assertTrue(any(p.get("d") for p in group.iter(SVG + "path")), row["model"])

    def test_readme_examples_and_comparison_tool_agree(self):
        files = package_source.collect()
        html = files["examples/compare.html"].decode()
        cases, _ = json.JSONDecoder().raw_decode(html.split("const cases = ", 1)[1])
        self.assertEqual(len(cases), 5)
        self.assertEqual(len({c["id"] for c in cases}), 5)
        sheets = [f'docs/assets/{case["id"]}-comparison.svg' for case in cases]
        for case, path in zip(cases, sheets):
            renders = case["renders"]
            self.assertCountEqual([r["model"] for r in renders], MODELS)
            totals = [float(r["total"]) for r in renders]
            self.assertEqual(totals, sorted(totals, reverse=True))
            scores = {r["model"]: float(r["total"]) for r in renders}
            if case["id"] == "art-075":
                self.assertEqual(totals, [71.77, 71.22, 65.33, 38.35, 36.27, 36.01, 28.55, 20.31])
            else:
                for teacher in ("GPT-6.2-Astra", "Gemini-4-Carbon"):
                    self.assertLessEqual(abs(scores["Unlimited-SVG"] - scores[teacher]), 3)
            for image in [case["input"], *(r["image"] for r in renders)]:
                self.assertIn(image.removeprefix("../"), files)
            self.check_comparison_svg(files, case, path)

        for doc in ("README.md", "README.zh-CN.md"):
            text = files[doc].decode()
            self.assertEqual(re.findall(r'src="([^"]+-comparison\.svg)"', text), sheets)
            for case, path in zip(cases, sheets):
                link = re.search(rf'<a href="{re.escape(path)}">\s*<img ([^>]+)>\s*</a>', text)
                self.assertIsNotNone(link, f"{doc} missing linked comparison for {path}")
                self.assertIn(f'src="{path}"', link[1])
                alt = re.search(r'alt="([^"]+)"', link[1])
                self.assertIsNotNone(alt)
                self.assertIn(case["id"], alt[1])
                ranking = ", ".join(f'{r["model"]} {r["total"]}' for r in case["renders"])
                self.assertIn(ranking, alt[1])

    def test_archive_is_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = package_source.build(Path(tmp) / "first")
            second = package_source.build(Path(tmp) / "second")
            self.assertEqual(first.read_bytes(), second.read_bytes())
            with zipfile.ZipFile(first) as z:
                self.assertIsNone(z.testzip())
                manifest = json.loads(z.read(f"{package_source.NAME}/manifest.json"))
                self.assertEqual(manifest["name"], package_source.NAME)
                self.assertEqual(first.name, manifest["name"] + "-source.zip")
                names = [n.split("/", 1)[1] for n in z.namelist()]
                self.assertEqual(sorted(package_source.FILES), names)
                self.assertNotIn("docs/RELEASE.md", names)
                self.assertIn("tools/fetch_resources.py", names)
                images = {n for n in names if n.endswith((".jpg", ".jpeg", ".png", ".webp", ".gif"))}
                logos = {"docs/assets/logo.png", "docs/assets/unlimited-logo.jpg"}
                cases = ("vehicle-012", "art-075", "nature-027", "wordart-070", "design-015")
                roles = ("ref", "ul", "gpt", "gemini", "claude", "qwen", "glm", "kimi", "ds")
                thumbnails = {f"docs/assets/{case}-{role}.jpg" for case in cases for role in roles}
                sheets = {f"docs/assets/{case}-comparison.svg" for case in cases}
                vectors = {n for n in names if n.startswith("docs/assets/") and n.endswith(".svg")}
                self.assertEqual(images, logos | thumbnails)
                self.assertTrue(images <= package_source.BINARY_SHA256.keys())
                badges = {f"docs/assets/{name}-badge.svg" for name in BADGES}
                self.assertEqual(vectors, sheets | badges | {"docs/assets/overview.svg", "docs/assets/overview-zh.svg"})
                for doc, expected in (("README.md", sheets | badges | {"docs/assets/overview.svg"}),
                                      ("README.zh-CN.md", sheets | badges | {"docs/assets/overview-zh.svg"}),
                                      ("examples/compare.html", thumbnails)):
                    text = z.read(f"{package_source.NAME}/{doc}").decode("utf-8")
                    used = set(re.findall(r'docs/assets/[\w.-]+\.(?:jpg|png|svg)', text))
                    self.assertEqual(used, logos | expected)
                for name, digest in package_source.BINARY_SHA256.items():
                    image = z.read(f"{package_source.NAME}/{name}")
                    self.assertEqual(hashlib.sha256(image).hexdigest(), digest)
                for name in names:
                    self.assertFalse(name.startswith(("data/", "runs/", "demo/", "." + "env")))
                    self.assertFalse(name.endswith((".whl", ".pth", ".log", ".jsonl", ".csv")))


if __name__ == "__main__":
    unittest.main()
