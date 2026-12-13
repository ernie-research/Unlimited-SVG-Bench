#!/usr/bin/env python3
"""Local, read-only viewer for Unlimited SVG Bench. Requires Pillow."""

import argparse
import csv
import io
import json
import math
import os
import re
import threading
import time
from datetime import datetime
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

from PIL import Image, ImageOps

SITE = Path(__file__).resolve().parent
ROOT = SITE.parent
MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
ASSETS = {"/": ("index.html", "text/html"), "/index.html": ("index.html", "text/html"),
          "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
COLORS = ["#008c72", "#5c6ed8", "#d6813a", "#ba5790", "#408fb5", "#7d65af", "#9b8130"]
DIMENSIONS = ("attribute", "action", "layout", "scene", "relation")
CATEGORIES = {"design": "设计图", "figure": "论文插图", "building": "建筑物", "face": "人脸",
              "anime": "动漫", "text": "文本", "wordart": "艺术字", "icon": "图标与标志",
              "infographic": "信息图与图表", "graphic": "平面设计与界面", "art": "艺术绘画",
              "animal": "动物", "product": "商品与静物", "scene": "多物体场景",
              "nature": "自然风光", "vehicle": "交通工具与机械"}
SOURCES = {"real": "真实图", "gen": "生成图"}
STATUSES = {"ok", "no_svg", "truncated", "violation", "parse_error", "render_error", "failed"}
SAFE_NAME = re.compile(r"[\w@+-][\w.@+-]*")


def safe(path):
    """Refuse links in any component, including intermediate data and run folders."""
    return not path.is_symlink() and not any(p.is_symlink() for p in path.parents)


def file_exists(path):
    return path.is_file() and safe(path)


def read_json(path, default=None):
    # Skip missing and incomplete writes. Only explicit display fields reach the API.
    if file_exists(path):
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if default is None or isinstance(value, type(default)):
                return value
        except (OSError, ValueError):
            pass
    return default


def number(value, fallback=0):
    return value if type(value) in (int, float) and math.isfinite(value) else fallback


def points(row):
    return {"picture": round(number(row.get("picture")) * 50, 2),
            "lpips": round(number(row.get("lpips_points")), 2),
            "psnr": round(number(row.get("psnr_points")), 2)}


def board(row, scale):
    return {**points(row), "total": round(number(row.get("total")) * scale, 2),
            "items": number(row.get("items", row.get("scored"))),
            "gate": number(row.get("gate_fails")), "incomplete": number(row.get("incomplete")),
            "dims": {k: round(number(v) * 100, 1) for k, v in row.get("dims", {}).items()
                     if k in DIMENSIONS and v is not None}}


def read_cases(data_dir, images):
    cases = {}
    for i, row in enumerate(read_json(data_dir / "items.json", [])):
        if not isinstance(row, dict):
            continue
        cid = row.get("id")
        if not isinstance(cid, str) or not SAFE_NAME.fullmatch(cid):
            continue
        cat, src = str(row.get("category", "")), str(row.get("source", ""))
        image = str(row.get("image", f"images/{cid}.jpg"))
        if re.fullmatch(r"images/[\w@+-][\w.@+-]*\.(?:jpg|jpeg|png|webp)", image, re.I):
            path = data_dir / image
            if file_exists(path):
                images[("orig", cid)] = path
        cases[cid] = {"id": cid, "order": number(row.get("order"), i + 1),
                      "cat": CATEGORIES.get(cat, cat), "src": SOURCES.get(src, src),
                      "width": number(row.get("W")), "height": number(row.get("H")),
                      "original": ("orig", cid) in images}
    return cases


def baseline_models(data_dir, cases, images):
    folder = data_dir / "baseline"
    data = read_json(folder / "leaderboard.json", {})
    # The distributed leaderboard already uses percentages for total scores.
    for row in data.get("board", []):
        name = row.get("model")
        if not isinstance(name, str) or not name:
            continue
        rows = [x for x in data.get("per_item", {}).get(name, [])
                if x["id"] in cases and not x.get("incomplete")]
        have = []
        if SAFE_NAME.fullmatch(name):
            previews = folder / "renders" / name
            if previews.is_dir() and safe(previews):
                for cid in cases:
                    path = previews / f"{cid}.png"
                    if file_exists(path):
                        have.append(cid)
                        images[("baseline", name, cid)] = path
        yield {"key": "baseline:" + name, "label": name, "kind": "baseline", "dir": name,
               "have": have, "count": len(have), "score": board(row, 1),
               "scores": {x["id"]: round(number(x["total"]), 2) for x in rows},
               "parts": {x["id"]: points(x) for x in rows}}


def read_psnr(path, cases):
    """Read measured dB values separately from the benchmark's point scores."""
    values = {}
    if file_exists(path):
        try:
            with path.open(encoding="utf-8", newline="") as stream:
                for row in csv.DictReader(stream):
                    if row.get("id") not in cases:
                        continue
                    value = float(row["psnr"])
                    if math.isfinite(value):
                        values[row["id"]] = round(value, 2)
                    elif value == math.inf:
                        values[row["id"]] = "∞"
        except (OSError, csv.Error, KeyError, ValueError, TypeError):
            pass
    return values


def run_models(runs_dir, cases, images, demo):
    if not (runs_dir.is_dir() and safe(runs_dir)):
        return
    for folder in sorted(runs_dir.iterdir()):
        if not (SAFE_NAME.fullmatch(folder.name) and folder.is_dir() and safe(folder)):
            continue
        if not ((folder / "items").is_dir() or file_exists(folder / "run.json")
                or file_exists(folder / "result.json")):
            continue
        cfg = read_json(folder / "run.json", {})
        if cfg.get("benchmark", MANIFEST["name"]) != MANIFEST["name"]:
            continue
        if "release" in cfg and cfg.get("prompt_sha256") != MANIFEST["prompts"]["prompts/work_prompt.txt"]:
            continue
        result = {} if demo else read_json(folder / "result.json", {})
        have, errors = [], {}
        for cid in cases:
            item = folder / "items" / cid
            path = item / "render.png"
            if file_exists(path):
                images[("run", folder.name, cid)] = path
                have.append(cid)
            else:
                status = read_json(item / "work.json", {}).get("status")
                if status in STATUSES:
                    errors[cid] = status
        yield {"key": "run:" + folder.name, "dir": folder.name, "label": folder.name, "kind": "run",
               "have": have, "count": len(have), "written": len(have) + len(errors), "errors": errors,
               "psnr_db": read_psnr(folder / "mse.csv", cases),
               "score": board(result["board"], 100) if result.get("board") else None,
               "scores": {x["id"]: round(100 * number(x["total"]), 2)
                          for x in result.get("per_item", []) if x["id"] in cases and not x.get("incomplete")}}


class Index:
    """Freeze one coherent gallery snapshot and its exact image allowlist."""

    def __init__(self, data_dir, runs_dir):
        self.data_dir, self.runs_dir = data_dir, runs_dir
        self.lock = threading.Lock()
        self.updated = None

    def snapshot(self, force=False):
        with self.lock:
            if force or self.updated is None or time.monotonic() - self.updated > 15:
                images = {}
                cases = read_cases(self.data_dir, images)
                demo = file_exists(self.data_dir.parent / ".usvg-demo")
                models = []
                if cases:
                    models = sorted(run_models(self.runs_dir, cases, images, demo), key=lambda m: -m["count"])
                    if not demo:
                        models.extend(baseline_models(self.data_dir, cases, images))
                for i, model in enumerate(models):
                    model["color"] = COLORS[i % len(COLORS)]
                metadata = {"total": len(cases), "generated": datetime.now().strftime("%m-%d %H:%M:%S"),
                            "models": models, "cases": list(cases.values()), "demo": demo}
                self.cached = json.dumps(metadata, ensure_ascii=False, allow_nan=False).encode(), images
                self.updated = time.monotonic()
            return self.cached


@lru_cache(maxsize=96)
def thumbnail(path, modified_ns):
    # The timestamp invalidates stale thumbnails. Keep the cache entirely in memory.
    with Image.open(path, formats=["JPEG", "PNG", "WEBP"]) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    image.thumbnail((640, 640), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    image.save(out, "JPEG", quality=87)
    return out.getvalue()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send_data(self, data, ctype):
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; "
                         "style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        try:
            if self.headers.get("Host", "").split(":")[0].lower() not in ("127.0.0.1", "localhost"):
                return self.send_error(403)
            url = urlsplit(self.path)
            if url.path in ASSETS:
                name, ctype = ASSETS[url.path]
                if not file_exists(SITE / name):
                    raise FileNotFoundError
                return self.send_data((SITE / name).read_bytes(), ctype + "; charset=utf-8")
            if url.path == "/api/meta":
                force = parse_qs(url.query).get("force") == ["1"]
                return self.send_data(self.server.index.snapshot(force)[0], "application/json")
            parts = unquote(url.path).split("/")
            if len(parts) < 4 or parts[1] not in ("thumb", "img"):
                raise FileNotFoundError
            # Never convert HTTP path components directly to file names.
            path = self.server.index.snapshot()[1].get(tuple(parts[2:]))
            if not path or not file_exists(path):
                raise FileNotFoundError
            if parts[1] == "thumb":
                return self.send_data(thumbnail(path, path.stat().st_mtime_ns), "image/jpeg")
            with Image.open(path, formats=["JPEG", "PNG", "WEBP"]) as image:
                ctype = image.get_format_mimetype()
            self.send_data(path.read_bytes(), ctype)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except (OSError, ValueError, Image.DecompressionBombError):
            self.send_error(404)

    do_HEAD = do_GET


def default_data():
    if os.environ.get("USVG_DATA_DIR"):
        return Path(os.environ["USVG_DATA_DIR"]).expanduser()
    local = ROOT / "data"
    sibling = ROOT.parent / "UnlimitedSVGBench-data"
    if not local.exists() and sibling.is_dir():
        return sibling
    return local


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--data-dir", type=Path, default=default_data())
    parser.add_argument("--runs-dir", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.index = Index(args.data_dir.expanduser().absolute(), args.runs_dir.expanduser().absolute())
        print(f"Unlimited SVG Bench · http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
