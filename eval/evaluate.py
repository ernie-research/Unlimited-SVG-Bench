"""Unlimited SVG Bench · 单轮多模态指令、默认长提示词与计分规则。

从项目根目录运行 python eval/evaluate.py check。
数据目录可通过 USVG_DATA_DIR 指定。用法和评测协议见 README.md 与 SCORING.md。
"""
import argparse
import base64
import csv
import hashlib
import io
import json
import math
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

try:
    import resvg_py
    from lxml import etree
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError as _e:
    sys.exit(f"缺少依赖库：{_e}。先在发布包根目录执行：pip install -r requirements.txt")

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = ROOT / "data"
if not DEFAULT_DATA.exists() and (ROOT.parent / "UnlimitedSVGBench-data").is_dir():
    DEFAULT_DATA = ROOT.parent / "UnlimitedSVGBench-data"
PKG = Path(os.environ.get("USVG_DATA_DIR") or DEFAULT_DATA).expanduser().resolve()
FONTS = PKG / "fonts"
LPIPS_DIR = PKG / "weights" / "lpips"
WORK_PROMPT = (ROOT / "prompts/work_prompt.txt").read_text(encoding="utf-8").strip()
JUDGE_PROMPT = (ROOT / "prompts/judge_prompt.txt").read_text(encoding="utf-8").strip()
MANIFEST = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
SEATS = MANIFEST["protocol"]["seats"]                   # 5 个裁判席位
WORK_TOKENS = MANIFEST["protocol"]["work_tokens"]       # 作答的输出上限（含思考）
RUBRIC_SHARE = MANIFEST["scoring"]["rubric_share"]      # 综合分 = 0.50 × 画面分 + (25/9) × LPIPS 档位 + (25/9) × PSNR 档位
LPIPS_POINTS = MANIFEST["scoring"]["lpips_points_per_grade"]
LPIPS_THRESHOLDS = MANIFEST["scoring"]["lpips_thresholds"]
PSNR_POINTS = MANIFEST["scoring"]["psnr_points_per_grade"]
PSNR_THRESHOLDS = MANIFEST["scoring"]["psnr_thresholds"]
PIC_KEYS = MANIFEST["scoring"]["picture_dims"]
JUDGE_TOKENS = 64000
TIMEOUT = {"work": 1800, "judge": 900}
ROUNDS = 3                      # 一次运行里，接口失败的任务最多再试几轮；下次运行还会接着试
BREAK_AFTER = 6                 # 同一个模型连续失败这么多次，这次运行就不再调用它（多半是接口不通）
GATE_TRIES = 4                  # 没画成（没有 SVG、截断、解析或渲染失败）时最多画几次；违规不重画
GATES = ("no_svg", "truncated", "parse_error", "violation", "render_error")   # 门槛失败，记 0 分
CODE_FULL_CHARS = 100_000       # 代码超过这么长时，裁判只看结构大纲
_print_lock = threading.Lock()


def log(*a):
    with _print_lock:
        print(time.strftime("[%H:%M:%S]"), *a, flush=True)


def read_json(path, default=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}.{threading.get_ident()}")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(path)


def load_items(a):
    items = read_json(PKG / "items.json")
    if not items:
        sys.exit(f"找不到有效的题目清单 {PKG / 'items.json'}")
    if a.ids:
        want = set(a.ids.split(","))
        unknown = want - {it["id"] for it in items}
        if unknown:
            sys.exit(f"未知题号 {sorted(unknown)}")
        items = [it for it in items if it["id"] in want]
    return items[:a.limit] if a.limit else items


def rubric_of(iid):
    return read_json(PKG / "rubrics" / f"{iid}.json")


# ------------------------------------------------------------------ 图片
def to_rgb(img):
    """路径或 PIL 图 -> RGB 图（透明底铺白）。"""
    if not isinstance(img, Image.Image):
        img = Image.open(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, "white")
        bg.paste(img, mask=img.split()[-1])
        return bg
    return img.convert("RGB")


def image_part(img, max_side=1024, quality=88):
    """路径或 PIL 图 -> OpenAI 格式的图片消息段。长边缩到 max_side，统一转 JPEG。"""
    img = to_rgb(img)
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return {"type": "image_url",
            "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}}


def text_part(text):
    return {"type": "text", "text": text}


def grid_image(img, max_side=1024):
    """路径或 PIL 图 -> 叠了量尺网格的 RGB 图：每 10% 宽、高一条线，上沿和左沿标 0.1 到 0.9。只给裁判看。"""
    img = to_rgb(img).copy()
    if max(img.size) > max_side:
        img.thumbnail((max_side, max_side), Image.LANCZOS)
    w, h = img.size
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    font = ImageFont.truetype(str(FONTS / "DejaVuSans.ttf"), 13)
    for i in range(1, 10):
        x, y, label = round(w * i / 10), round(h * i / 10), f"0.{i}"
        for xy in ((x, 0, x, h), (0, y, w, y)):         # 白底黑芯：深色、浅色背景上都看得见
            d.line(xy, fill=(255, 255, 255, 150), width=3)
            d.line(xy, fill=(0, 0, 0, 190), width=1)
        for px, py in ((x + 3, 2), (3, y + 2)):
            d.rectangle((px - 1, py, px + 23, py + 15), fill=(255, 255, 255, 215))
            d.text((px, py), label, fill=(200, 0, 0, 255), font=font)
    return Image.alpha_composite(img.convert("RGBA"), layer).convert("RGB")


# ------------------------------------------------------------------ SVG：取代码、门槛、渲染
FONT_KW = dict(font_dirs=[str(FONTS)], skip_system_fonts=True, font_family="Noto Sans CJK SC",
               sans_serif_family="Noto Sans CJK SC", serif_family="Noto Serif CJK SC",
               monospace_family="DejaVu Sans")


def tag(el):
    return etree.QName(el).localname if isinstance(el.tag, str) else ""


def extract_svg(reply):
    """模型回复 -> SVG 代码；没有完整的 <svg>…</svg> 时返回 None。"""
    i, j = reply.find("<svg"), reply.rfind("</svg>")
    return reply[i:j + 6] if 0 <= i < j else None


def parse(svg, keep_comments=False):
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=True, remove_comments=not keep_comments)
    root = etree.fromstring(svg.encode("utf-8"), parser)
    if tag(root) != "svg":
        raise ValueError("root element is not <svg>")
    return root


def violations(root):
    """合规门槛：返回违规原因列表，空列表表示合规。"""
    bad = set()
    for el in root.iter():
        t = tag(el)
        if t in ("image", "foreignObject", "script", "iframe"):
            bad.add(f"<{t}>")
        for k, v in el.attrib.items():
            name = etree.QName(k).localname
            if name == "href" and not v.startswith("#"):
                bad.add("external or data href")
            if name.startswith("on"):
                bad.add("event handler")
            if "url(" in v and not re.search(r"url\(\s*['\"]?#", v):
                bad.add("external url()")
        if t == "style" and el.text and re.search(r"@import|url\(\s*['\"]?(?!#)", el.text):
            bad.add("external css")
    return sorted(bad)


def size_of(root):
    """画布宽高（用户单位）。优先 viewBox，其次 width/height。"""
    vb = re.split(r"[\s,]+", (root.get("viewBox") or "").strip())
    if len(vb) == 4:
        try:
            return float(vb[2]), float(vb[3])
        except ValueError:
            pass

    def num(v):
        m = re.match(r"\s*([0-9.]+)", v or "")
        return float(m.group(1)) if m else None
    return num(root.get("width")) or 300.0, num(root.get("height")) or 150.0


def render(svg, long_side=1024, background="#ffffff"):
    """SVG 代码 -> PIL 图：resvg，长边 1024，白底，只用 fonts/ 里的字体。渲染失败抛异常。"""
    w, h = size_of(parse(svg))
    kw = dict(width=long_side) if w >= h else dict(height=long_side)
    png = resvg_py.svg_to_bytes(svg_string=svg, background=background, **FONT_KW, **kw)
    return Image.open(io.BytesIO(bytes(png))).convert("RGB")


def code_stats(svg):
    """代码的客观统计（只写进记录，不计分）。"""
    root = parse(svg, keep_comments=True)
    counts, comments = {}, 0
    for el in root.iter():
        if isinstance(el, etree._Comment):
            comments += 1
            continue
        t = tag(el)
        if t:
            counts[t] = counts.get(t, 0) + 1
    return {"chars": len(svg), "elements": sum(counts.values()), "comments": comments, "counts": counts}


def outline(svg, max_lines=600):
    """给裁判看的结构大纲：每个元素一行，带标签、id、关键属性；路径数据截断。"""
    root = parse(svg)
    lines, total = [], [0]

    def walk(el, depth):
        t = tag(el)
        if not t:
            return
        total[0] += 1
        if len(lines) < max_lines:
            attrs = []
            for k, v in el.attrib.items():
                name = etree.QName(k).localname
                if name in ("d", "points"):
                    v = v[:48] + ("…" if len(v) > 48 else "")
                elif len(v) > 60:
                    v = v[:60] + "…"
                attrs.append(f'{name}="{v}"')
            text = ""
            if t in ("text", "title", "tspan") and (el.text or "").strip():
                text = " :: " + el.text.strip()[:60]
            lines.append(f'{"  " * depth}<{t}> {" ".join(attrs)}{text}')
        for c in el:
            walk(c, depth + 1)

    walk(root, 0)
    if total[0] > max_lines:
        lines.append(f"… ({total[0] - max_lines} more elements not shown; {total[0]} in total)")
    return "\n".join(lines)


def check_and_render(wd, text, meta, attempts):
    """一份回复 -> 取出 SVG -> 门槛检查 -> 渲染。写 reply.txt、out.svg、render.png、work.json，返回状态。"""
    wd.mkdir(parents=True, exist_ok=True)
    (wd / "reply.txt").write_text(text, encoding="utf-8")
    res = {"meta": meta, "attempts": attempts}
    code = extract_svg(text)
    if code is None:
        res["status"] = "truncated" if meta.get("finish_reason") == "length" else "no_svg"
    else:
        (wd / "out.svg").write_text(code, encoding="utf-8")
        try:
            bad = violations(parse(code))
        except Exception as e:  # noqa: BLE001
            res.update(status="parse_error", error=str(e)[:300])
        else:
            if bad:
                res.update(status="violation", violations=bad)
            else:
                try:
                    render(code).save(wd / "render.png")
                    res.update(status="ok", stats=code_stats(code))
                except Exception as e:  # noqa: BLE001
                    res.update(status="render_error", error=str(e)[:300])
    write_json(wd / "work.json", res)
    return res["status"]


# ------------------------------------------------------------------ 模型调用（OpenAI 兼容的 /chat/completions）
TOKEN_FIELDS = ("max_tokens", "max_completion_tokens")
PROTOCOL = {"source": "work", "backend": "chat",
            "prompt_sha256": MANIFEST["prompts"]["prompts/work_prompt.txt"],
            "work_tokens": WORK_TOKENS, "gate_tries": GATE_TRIES}


def check_prompts():
    for name, digest in MANIFEST["prompts"].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            sys.exit(f"提示词校验失败，请恢复发布版本的 {name}。")


def auth_headers(cfg):
    """Read the secret for this request only. Do not persist endpoint or headers."""
    name = cfg.get("api_key_env", "OPENAI_API_KEY")
    if not isinstance(name, str) or not re.fullmatch(r"[a-zA-Z_][a-zA-Z0-9_]*", name):
        sys.exit("请提供合法的密钥环境变量名。")
    secret = os.environ.get(name)
    if not secret:
        sys.exit("请设置调用模型所需的密钥环境变量。")
    return {"Authorization": "Bearer " + secret}


def validate_endpoint(url):
    try:
        parsed = urlsplit(url) if isinstance(url, str) else None
    except ValueError:
        parsed = None
    if (not parsed or parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.query or parsed.fragment
            or parsed.hostname.endswith(".example")):
        sys.exit("请使用有效的服务地址。认证信息只通过环境变量提供。")


def _post(url, headers, body, timeout, stream):
    """发一次请求，返回和非流式响应同样结构的结果。流式时把正文片段拼起来。"""
    if stream:
        body = {**body, "stream": True, "stream_options": {"include_usage": True}}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    if not stream:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)
    t0, parts, usage, fin, served = time.time(), [], None, None, None
    with urllib.request.urlopen(req, timeout=min(timeout, 600)) as r:
        for packet in r:
            if time.time() - t0 > timeout:
                raise TimeoutError(f"stream exceeded {timeout}s")
            line = packet.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            o = json.loads(data)
            if o.get("error"):
                raise RuntimeError("stream returned an error")
            usage = o.get("usage") or usage
            served = o.get("model") or served
            for ch in o.get("choices") or []:
                d = ch.get("delta") or {}
                if d.get("content"):
                    parts.append(d["content"])
                fin = ch.get("finish_reason") or fin
    if fin is None:                                  # 连接中途断了：不能当成模型自己写完的
        raise RuntimeError(f"stream cut off without finish_reason after {len(''.join(parts))} chars")
    return {"choices": [{"message": {"content": "".join(parts)}, "finish_reason": fin}], "usage": usage, "model": served}


def chat(cfg, content, max_tokens, timeout, stream=False, retries=4):
    """调用一次模型：单轮、无 system 提示、无工具，不传温度和思考开关（用接口默认）。

    cfg 包含地址、模型、环境变量名和输出长度字段名。
    返回 (text, meta)。空回复、限流和网络错误会重试，最终失败抛 RuntimeError。"""
    field = cfg.get("tokens_param", "max_tokens")
    if field not in TOKEN_FIELDS:
        raise ValueError("Unsupported output length field")
    body = {"model": cfg["model"], "messages": [{"role": "user", "content": content}],
            field: max_tokens}
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    headers = {"Content-Type": "application/json", **auth_headers(cfg)}
    last, attempt, waits = None, 0, 0
    while True:
        t = time.time()
        try:
            resp = _post(url, headers, body, timeout, stream)
            choice = resp["choices"][0]
            text = choice["message"].get("content") or ""
            meta = {"finish_reason": choice.get("finish_reason"), "usage": resp.get("usage"),
                    "seconds": round(time.time() - t, 1), "attempt": attempt, "waits_429": waits,
                    "served_by": resp.get("model"), "requested_model": cfg["model"]}
            if text.strip():
                return text, meta
            last = RuntimeError(f"empty content, finish_reason={meta['finish_reason']}, usage={meta['usage']}")
            if meta["finish_reason"] == "length":   # 输出上限用完了，重试也一样
                break
        except urllib.error.HTTPError as e:
            last = RuntimeError(f"HTTP {e.code}")
            if e.code in (400, 401, 403, 404):      # 参数或权限问题，重试没有意义
                break
            if e.code == 429 and waits < 25:        # 限流：不占重试次数，等久一点再来
                waits += 1
                time.sleep(min(90, 15 * waits) + random.uniform(0, 10))
                continue
        except Exception as e:  # noqa: BLE001 - 超时、断连等
            last = RuntimeError(type(e).__name__)
        if attempt >= retries:
            break
        attempt += 1
        time.sleep(20 * attempt + random.uniform(0, 10))
    raise RuntimeError(str(last))


def parse_json(text):
    """从模型回复里取出 JSON（容忍代码围栏和前后说明文字）。"""
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        return json.loads(text)
    except ValueError:
        pass
    for open_c, close_c in ("{}", "[]"):
        i, j = text.find(open_c), text.rfind(close_c)
        if 0 <= i < j:
            try:
                return json.loads(text[i:j + 1])
            except ValueError:
                continue
    raise ValueError("no JSON in reply: " + text[:200])


# ------------------------------------------------------------------ 任务调度
def todo(path):
    """这个任务还要不要做：没做过，或者上次接口失败了（失败的任务每次运行都会再试）。"""
    r = read_json(path)
    return r is None or r.get("status") == "failed"


def failed(path, err):
    prev = read_json(path, {})
    write_json(path, {"status": "failed", "error": str(err)[:500], "tries": prev.get("tries", 0) + 1})


def run_jobs(make, desc, workers):
    """make() 返回还要做的任务 [(标识, 无参函数, 分组)]。每个分组（一个模型）有自己的一组线程。
    失败的任务下一轮再试，一次运行最多 ROUNDS 轮；某一轮一个都没成功就不再试。
    一个分组连续失败 BREAK_AFTER 次，这次运行就不再调用它，剩下的任务留到下次运行。
    返回 {停掉的分组: 最后一次的错误}。"""
    dead = {}
    for n in range(1, ROUNDS + 1):
        jobs = [j for j in make() if j and j[2] not in dead]
        if not jobs:
            break
        log(f"{desc} 第 {n} 轮：{len(jobs)} 个任务")
        total, state, lock, t0 = len(jobs), {"done": 0, "fails": 0, "skipped": 0}, threading.Lock(), time.time()
        streak = Counter()

        def run(job):
            group, err, tripped = job[2], None, False
            with lock:
                skip = group in dead
                state["skipped"] += skip
            if not skip:
                try:
                    job[1]()
                except Exception as e:  # noqa: BLE001 - 单条出错只记录不中断
                    err = e
            with lock:
                state["done"] += 1
                state["fails"] += err is not None
                if not skip:
                    streak[group] = streak[group] + 1 if err is not None else 0
                    if streak[group] >= BREAK_AFTER and group not in dead:
                        dead[group], tripped = repr(err)[:300], True
                done, fails, skipped = state["done"], state["fails"], state["skipped"]
            if err is not None:
                log(f"{desc} 失败 {str(job[0])[-70:]}: {repr(err)[:240]}")
            if tripped:
                log(f"{desc}：{group} 连续失败 {BREAK_AFTER} 次，这次运行不再调用它，剩下的任务留到下次运行")
            if done % 50 == 0 or done == total:
                log(f"{desc} {done}/{total}，失败 {fails}，跳过 {skipped}，用时 {(time.time() - t0) / 60:.1f} 分钟")

        pools = []
        for group in dict.fromkeys(j[2] for j in jobs):
            ex = ThreadPoolExecutor(workers(group), thread_name_prefix=group)
            pools.append(ex)
            for j in jobs:
                if j[2] == group:
                    ex.submit(run, j)
        for ex in pools:
            ex.shutdown(wait=True)
        if state["fails"] + state["skipped"] == total:      # 这一轮一个都没成功：再试也多半一样
            break
    return dead


def item_dir(out, iid):
    return Path(out) / "items" / iid


def status_counts(out, items):
    return Counter((read_json(item_dir(out, it["id"]) / "work.json") or {}).get("status", "missing") for it in items)


# ------------------------------------------------------------------ 第 1 步：作答
def record_run(out, **settings):
    """Check the settings before reusing cached answers from an earlier run."""
    path = Path(out) / "run.json"
    run = read_json(path, {})
    run.pop("release", None)
    settings["benchmark"] = MANIFEST["name"]
    for k, value in settings.items():
        if k in run and run[k] != value:
            sys.exit(f"{k} 与之前的记录不同。请为新实验指定独立的 --out 目录。")
    write_json(path, {**run, **settings})


def require_standard_run(out):
    """Do not mix submissions generated with other protocols into the same run."""
    path = Path(out) / "run.json"
    run = read_json(path, {})
    if (not isinstance(run, dict) or run.get("benchmark", MANIFEST["name"]) != MANIFEST["name"]
            or any(run.get(k) != v for k, v in PROTOCOL.items())):
        sys.exit("结果目录缺少匹配的标准作答记录。请先在新目录运行 work。")


def step_work(a):
    check_prompts()
    items = load_items(a)
    endpoints = [u.strip().rstrip("/") for u in a.base_url.split(",") if u.strip()]
    if not endpoints or not a.model:
        sys.exit("请配置服务地址和模型名称。")
    for url in endpoints:
        validate_endpoint(url)
    order = {it["id"]: n for n, it in enumerate(items)}
    cfg = {"model": a.model, "api_key_env": a.api_key_env, "tokens_param": a.tokens_param}
    auth_headers(cfg)
    out = Path(a.out)
    if (out / "run.json").exists() or (out / "items").exists():
        require_standard_run(out)
    record_run(out, **PROTOCOL, model=a.model)

    def job(it):
        wd = item_dir(a.out, it["id"])
        path = wd / "work.json"
        prev = read_json(path) or {}
        again = (prev.get("status") in GATES and prev.get("status") != "violation"
                 and prev.get("attempts", 1) < GATE_TRIES)
        if not (todo(path) or again):
            return None

        def fn():
            prompt = WORK_PROMPT.format(W=it["W"], H=it["H"], budget=WORK_TOKENS)
            attempts = prev.get("attempts", 1) + 1 if again else 1
            url = endpoints[order[it["id"]] % len(endpoints)]
            try:
                text, meta = chat({**cfg, "base_url": url},
                                  [image_part(PKG / it["image"]), text_part(prompt)],
                                  max_tokens=WORK_TOKENS, timeout=a.timeout,
                                  stream=not a.no_stream, retries=3)
            except RuntimeError as e:
                if "finish_reason=length" in str(e):      # 额度全花在思考上，一个字没写出来
                    write_json(path, {"status": "truncated", "error": str(e)[:300], "attempts": attempts})
                    return
                failed(path, e)
                raise
            check_and_render(wd, text, meta, attempts)
        return path, fn, a.model

    dead = run_jobs(lambda: [job(it) for it in items], "作答", lambda g: a.workers)
    counts = status_counts(a.out, items)
    log("作答状态：", dict(counts))
    for g, err in dead.items():
        log(f"{g} 连续失败，这次运行已经停止调用它。最后一次的错误：{err}")
    if counts["failed"] + counts["missing"]:
        log(f"还有 {counts['failed'] + counts['missing']} 题没有作答成功（接口失败）。接口正常后重跑本步，只会补这些题。")


# ------------------------------------------------------------------ 第 2 步：裁判判断
def judge_content(it, idir):
    """给裁判的一条消息：原图、渲染图、两张带网格的图、提示词（含全部题目和代码）。返回 (消息段, 题号)。"""
    rub = rubric_of(it["id"])
    code = (idir / "out.svg").read_text(encoding="utf-8")
    if len(code) <= CODE_FULL_CHARS:
        note, title, body = "The participant's complete SVG code, at the end of this message.", "SVG code:", code
    else:
        note = (f"The SVG code is {len(code)} characters long, too long to show in full; at the end of this message is "
                "an outline with one line per element (path data truncated) and element statistics.")
        title = f"Element statistics: {code_stats(code)['counts']}\nCode outline:"
        body = outline(code)
    qs = "\n".join(f"{q['id']} [{q['dim']}] {q['q']}" for q in rub["questions"])
    prompt = JUDGE_PROMPT.format(code_note=note, questions=qs, code_title=title, code=body)
    orig, rend = PKG / it["image"], idir / "render.png"
    content = [image_part(orig), image_part(rend), image_part(grid_image(orig)), image_part(grid_image(rend)),
               text_part(prompt)]
    return content, [q["id"] for q in rub["questions"]]


def judge_parse(text, qids):
    """裁判回复 -> 答案。JSON 解析失败时（常见原因：评语里有没转义的英文引号）按 "q1": true 的模式逐题抽取。
    漏答任何一题都抛 KeyError。"""
    try:
        o = parse_json(text)
        ans, comment = o["answers"], str(o.get("comment") or "")[:200]
    except (ValueError, KeyError, TypeError):
        ans = dict(re.findall(r'"(q\d+)"\s*:\s*"?(true|false)"?', text, re.I))
        m = re.search(r'"comment"\s*:\s*"(.*)', text, re.S)
        comment = m.group(1).rstrip('"}\n ')[:200] if m else ""
    out = {}
    for q in qids:
        v = ans[q]
        if not isinstance(v, bool):
            v = {"true": True, "yes": True, "1": True, "false": False, "no": False, "0": False}[str(v).strip().lower()]
        out[q] = v
    return {"answers": out, "comment": comment}


def judges_of(out):
    return read_json(Path(out) / "run.json", {}).get("judges") or SEATS


def step_judge(a):
    items = load_items(a)
    table = read_json(a.judges)
    if not isinstance(table, dict) or set(table) - set(SEATS):
        sys.exit(f"请检查裁判配置 {a.judges}（照 eval/judges.example.json 写一份）")
    check_prompts()
    names = [s for s in SEATS if s != a.exclude_judge]
    if a.exclude_judge and a.exclude_judge not in SEATS:
        sys.exit("请检查回避自评的裁判席位。")
    for seat in names:
        cfg = table.get(seat)
        allowed = {"model", "base_url", "api_key_env", "tokens_param", "concurrency"}
        if not isinstance(cfg, dict) or set(cfg) - allowed:
            sys.exit(f"请检查 {seat} 配置，只填写示例规定的字段。")
        if not isinstance(cfg.get("model"), str) or not cfg["model"].strip() or cfg["model"].startswith("YOUR-"):
            sys.exit(f"请设置 {seat} 的实际模型名称。")
        if type(cfg.get("concurrency", 4)) is not int or cfg.get("concurrency", 4) < 1:
            sys.exit(f"请为 {seat} 指定正整数并发数。")
        validate_endpoint(cfg.get("base_url", ""))
        if cfg.get("tokens_param", "max_tokens") not in TOKEN_FIELDS:
            sys.exit(f"请检查 {seat} 的输出长度字段。")
        auth_headers(cfg)
    record_run(a.out, judges=names, judge_models={s: table[s]["model"] for s in names})

    def job(it, judge):
        idir = item_dir(a.out, it["id"])
        path = idir / "judge" / f"{judge}.json"
        if not todo(path):
            return None

        def fn():
            content, qids = judge_content(it, idir)
            obj, err = None, None
            for _ in range(2):
                try:
                    text, meta = chat(table[judge], content, max_tokens=JUDGE_TOKENS, timeout=TIMEOUT["judge"])
                except RuntimeError as e:          # 接口失败：chat 里已经重试过
                    err = e
                    break
                try:
                    obj = judge_parse(text, qids)
                    break
                except (KeyError, TypeError) as e:  # 漏答了题：再问一次
                    err = RuntimeError(f"{judge}: incomplete answers: {e!r}")
            if obj is None:
                failed(path, err)
                raise err
            write_json(path, {"status": "ok", **obj, "meta": meta})
        return path, fn, judge

    def make():
        return [job(it, j) for it in items for j in names
                if (read_json(item_dir(a.out, it["id"]) / "work.json") or {}).get("status") == "ok"]

    dead = run_jobs(make, "裁判", lambda g: table[g].get("concurrency", 4))
    done = Counter({j: 0 for j in names})
    for it in items:
        for j in names:
            done[j] += (read_json(item_dir(a.out, it["id"]) / "judge" / f"{j}.json") or {}).get("status") == "ok"
    ok = status_counts(a.out, items)["ok"]
    log("每位裁判评完的作品数：", dict(done), "，画成的作品数：", ok)
    for j, err in dead.items():
        log(f"裁判 {j} 连续失败，这次运行已经停止调用它。最后一次的错误：{err}")
    pending = [j for j in names if done[j] < ok]
    if pending:
        log(f"没评完的裁判：{pending}。接口正常后重跑本步，只会补没评完的。"
            "一件作品最多允许缺 1 位裁判，缺得更多按未评完计 0 分（见 SCORING.md）。")


# ------------------------------------------------------------------ 第 3 步：相似度（LPIPS + MSE/PSNR）
def prep_image(path, size):
    """铺白底并缩到指定尺寸（Lanczos，保持比例，余白补白）。LPIPS 和 MSE 共用同一预处理。"""
    with Image.open(path) as source:
        rgba = ImageOps.exif_transpose(source).convert("RGBA")
        rgb = Image.new("RGB", rgba.size, "white")
        rgb.paste(rgba, mask=rgba.getchannel("A"))
        return ImageOps.pad(rgb, size, method=Image.Resampling.LANCZOS, color="white")


def similarity_size(W, H):
    scale = 256 / max(W, H)                         # 两张图都缩到原图长边 256 对应的尺寸
    return tuple(max(64, round(v * scale)) for v in (W, H))


def psnr_of(mse):
    return math.inf if mse <= 0 else -10.0 * math.log10(mse)


def mse_value(path_a, path_b, W, H):
    """在 [0, 1] 归一化 RGB 上算 MSE（全像素、三通道取平均）。"""
    import numpy as np
    size = similarity_size(W, H)
    a = np.asarray(prep_image(path_a, size), dtype=np.float64) / 255.0
    b = np.asarray(prep_image(path_b, size), dtype=np.float64) / 255.0
    return float(np.mean((a - b) ** 2))


def similarity_fn():
    """准备 LPIPS（AlexNet v0.1）与 MSE，返回 compute(图 A, 图 B, W, H) -> (lpips_distance, mse)。"""
    import warnings
    hint = "先在发布包根目录执行：pip install -r requirements.txt"
    warnings.filterwarnings("ignore", category=UserWarning, module="torchvision")   # lpips 用的旧参数名，不影响结果
    try:
        import numpy as np
        import torch
        from torchvision.transforms.functional import to_tensor
    except ImportError as e:
        sys.exit(f"缺少依赖库：{e}。{hint}")
    wheel, calibration = LPIPS_DIR / "lpips-0.1.4-py3-none-any.whl", LPIPS_DIR / "alex.pth"
    for f in (wheel, calibration, LPIPS_DIR / "checkpoints" / "alexnet-owt-7be5be79.pth"):
        if not f.is_file():
            sys.exit(f"缺 LPIPS 文件 {f}：发布包不完整，跑 python eval/evaluate.py check 看缺了什么")
        digest = MANIFEST["files"][f.relative_to(PKG).as_posix()]
        with f.open("rb") as fh:
            h = hashlib.sha256()
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        if h.hexdigest() != digest:
            sys.exit(f"LPIPS 文件校验失败，已停止加载 {f.name}")
    sys.path.insert(0, str(wheel))                      # lpips 0.1.4 直接从包里的 wheel 导入，不用安装
    try:
        import lpips
    except ImportError as e:                            # lpips 自己要用 numpy、scipy、tqdm
        sys.exit(f"导入 lpips 失败：{e}。{hint}")
    torch.hub.set_dir(str(LPIPS_DIR))                   # AlexNet 主干从 weights/lpips/checkpoints/ 读，不联网
    metric = lpips.LPIPS(net="alex", version="0.1", model_path=str(calibration), verbose=False).eval()

    def compute(path_a, path_b, W, H):
        size = similarity_size(W, H)
        img_a = prep_image(path_a, size)
        img_b = prep_image(path_b, size)
        arr_a = np.asarray(img_a, dtype=np.float64) / 255.0
        arr_b = np.asarray(img_b, dtype=np.float64) / 255.0
        mse = float(np.mean((arr_a - arr_b) ** 2))
        ta = to_tensor(img_a).mul_(2).sub_(1)
        tb = to_tensor(img_b).mul_(2).sub_(1)
        with torch.inference_mode():
            dist = metric(ta[None], tb[None]).item()
        return dist, mse
    return compute


def step_lpips(a):
    compute = similarity_fn()
    items = load_items(a)
    lp_rows, mse_rows = [], []
    for n, it in enumerate(items, 1):
        idir = item_dir(a.out, it["id"])
        if (read_json(idir / "work.json") or {}).get("status") != "ok":
            continue
        distance, mse = compute(PKG / it["image"], idir / "render.png", it["W"], it["H"])
        if not math.isfinite(distance) or distance < 0:
            sys.exit(f"{it['id']}: LPIPS 数值异常 {distance}")
        if not math.isfinite(mse) or mse < 0:
            sys.exit(f"{it['id']}: MSE 数值异常 {mse}")
        psnr = psnr_of(mse)
        lp_rows.append([it["id"], distance, 100 * math.exp(-distance), mse, psnr])
        mse_rows.append([it["id"], mse, psnr])
        if n % 100 == 0:
            log(f"LPIPS + MSE {n}/{len(items)}")
    path = Path(a.out) / "lpips.csv"
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["id", "lpips_distance", "similarity_100", "mse", "psnr"])
        wr.writerows(lp_rows)
    tmp.replace(path)
    mpath = Path(a.out) / "mse.csv"
    mtmp = mpath.with_name(mpath.name + ".tmp")
    with mtmp.open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["id", "mse", "psnr"])
        wr.writerows(mse_rows)
    mtmp.replace(mpath)
    log(f"LPIPS + MSE 算完 {len(lp_rows)} 件 -> {path}，{mpath}")


def step_mse(a):
    """只算像素级 MSE/PSNR（不依赖 torch），适合已有 v1 lpips.csv 时快速补算。"""
    items = load_items(a)
    rows = []
    for n, it in enumerate(items, 1):
        idir = item_dir(a.out, it["id"])
        if (read_json(idir / "work.json") or {}).get("status") != "ok":
            continue
        mse = mse_value(PKG / it["image"], idir / "render.png", it["W"], it["H"])
        if not math.isfinite(mse) or mse < 0:
            sys.exit(f"{it['id']}: MSE 数值异常 {mse}")
        rows.append([it["id"], mse, psnr_of(mse)])
        if n % 100 == 0:
            log(f"MSE {n}/{len(items)}")
    path = Path(a.out) / "mse.csv"
    tmp = path.with_name(path.name + ".tmp")
    with tmp.open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["id", "mse", "psnr"])
        wr.writerows(rows)
    tmp.replace(path)
    log(f"MSE 算完 {len(rows)} 件 -> {path}")


# ------------------------------------------------------------------ 第 4 步：计分（规则见 SCORING.md）
def score_item(it, work, judgements, n_judges, similarity, mse):
    """一件作品的分数。work：work.json；judgements：评完的各位裁判的 {题号: True/False}；
    n_judges：应有的裁判人数；similarity：LPIPS 相似度 S（0 到 100）；mse：[0,1] RGB 均方误差。"""
    scored = [q for q in rubric_of(it["id"])["questions"] if q["scored"]]
    available, earned = Counter(), Counter()
    for q in scored:
        available[q["dim"]] += q["weight"]
    row = {"id": it["id"], "category": it["category"], "status": (work or {}).get("status", "missing_work"),
           "incomplete": False, "judges": len(judgements), "picture": 0.0,
           "lpips_similarity": None, "lpips_grade": None, "lpips_points": 0.0,
           "mse": None, "psnr": None, "psnr_grade": None, "psnr_points": 0.0,
           "similarity_points": 0.0, "total": 0.0}
    if row["status"] in GATES:                          # 门槛失败：0 分
        pass
    elif row["status"] != "ok" or not judgements or len(judgements) < n_judges - 1:   # 没作答成，或裁判缺了不止 1 位：未评完，0 分
        row["incomplete"] = True
    else:
        if similarity is None:
            sys.exit(f"{it['id']}: 没有 LPIPS，先跑 lpips（或 similarity）这一步")
        if mse is None:
            sys.exit(f"{it['id']}: 没有 MSE，先跑 lpips（或 mse）这一步")
        for q in scored:                                # 每题通过率 = 判 true 的裁判比例
            earned[q["dim"]] += q["weight"] * sum(j[q["id"]] for j in judgements) / len(judgements)
        row["picture"] = sum(earned.values())           # 题权和为 1
        row["lpips_similarity"] = similarity
        row["lpips_grade"] = sum(similarity >= t for t in LPIPS_THRESHOLDS)
        row["lpips_points"] = LPIPS_POINTS * row["lpips_grade"]
        row["mse"] = mse
        row["psnr"] = psnr_of(mse)
        row["psnr_grade"] = sum(row["psnr"] >= t for t in PSNR_THRESHOLDS)
        row["psnr_points"] = PSNR_POINTS * row["psnr_grade"]
        row["similarity_points"] = row["lpips_points"] + row["psnr_points"]
        row["total"] = RUBRIC_SHARE * row["picture"] + row["similarity_points"] / 100.0
    row["dims"] = {d: earned[d] / w for d, w in available.items()}
    return row


def summarize(rows):
    lp_grades = Counter(r["lpips_grade"] for r in rows)
    ps_grades = Counter(r["psnr_grade"] for r in rows)
    ok_mse = [r["mse"] for r in rows if r["mse"] is not None]
    ok_psnr = [r["psnr"] for r in rows if r["psnr"] is not None and math.isfinite(r["psnr"])]
    cats = sorted({r["category"] for r in rows})
    return {"items": len(rows), "total": mean(r["total"] for r in rows), "picture": mean(r["picture"] for r in rows),
            "lpips_points": mean(r["lpips_points"] for r in rows),
            "psnr_points": mean(r["psnr_points"] for r in rows),
            "similarity_points": mean(r["similarity_points"] for r in rows),
            "mse_mean": mean(ok_mse) if ok_mse else None,
            "psnr_mean": mean(ok_psnr) if ok_psnr else None,
            "categories": {c: mean(v) if (v := [r["total"] for r in rows if r["category"] == c]) else None for c in cats},
            "dims": {d: mean(v) if (v := [r["dims"][d] for r in rows if d in r["dims"]]) else None for d in PIC_KEYS},
            "lpips_grade_counts": [lp_grades[g] for g in range(len(LPIPS_THRESHOLDS) + 1)],
            "psnr_grade_counts": [ps_grades[g] for g in range(len(PSNR_THRESHOLDS) + 1)],
            "gate_fails": sum(r["status"] in GATES for r in rows), "incomplete": sum(r["incomplete"] for r in rows)}


def step_score(a):
    items = load_items(a)
    judges = judges_of(a.out)
    similarity, mses = {}, {}
    if (Path(a.out) / "lpips.csv").is_file():
        with (Path(a.out) / "lpips.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                similarity[r["id"]] = float(r["similarity_100"])
                if r.get("mse"):
                    mses[r["id"]] = float(r["mse"])
    if (Path(a.out) / "mse.csv").is_file():
        with (Path(a.out) / "mse.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("mse"):
                    mses[r["id"]] = float(r["mse"])
    # 兼容直接复用 v1 产出目录（有 lpips.csv 但缺 mse.csv）的情况：当场按渲染图补算缺的 MSE
    missing_mse = [it for it in items if it["id"] not in mses
                   and (read_json(item_dir(a.out, it["id"]) / "work.json") or {}).get("status") == "ok"
                   and (item_dir(a.out, it["id"]) / "render.png").is_file()]
    if missing_mse:
        log(f"未找到完整的 mse.csv，正在自动补算 {len(missing_mse)} 件作品的 MSE……")
        for it in missing_mse:
            mses[it["id"]] = mse_value(PKG / it["image"], item_dir(a.out, it["id"]) / "render.png", it["W"], it["H"])
        mpath = Path(a.out) / "mse.csv"
        mtmp = mpath.with_name(mpath.name + ".tmp")
        with mtmp.open("w", newline="", encoding="utf-8") as f:
            wr = csv.writer(f)
            wr.writerow(["id", "mse", "psnr"])
            for iid, mv in mses.items():
                wr.writerow([iid, mv, psnr_of(mv)])
        mtmp.replace(mpath)
    rows = []
    for it in items:
        idir = item_dir(a.out, it["id"])
        res = [read_json(idir / "judge" / f"{j}.json") for j in judges]
        rows.append(score_item(it, read_json(idir / "work.json"), [r["answers"] for r in res if r and r.get("status") == "ok"],
                               len(judges), similarity.get(it["id"]), mses.get(it["id"])))
    board = summarize(rows)
    with (Path(a.out) / "scores.csv").open("w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["id", "category", "status", "incomplete", "judges", "picture",
                     "lpips_similarity", "lpips_grade", "lpips_points",
                     "mse", "psnr", "psnr_grade", "psnr_points", "total"])
        for r in rows:
            wr.writerow([r["id"], r["category"], r["status"], int(r["incomplete"]), r["judges"], round(r["picture"], 6),
                         None if r["lpips_similarity"] is None else round(r["lpips_similarity"], 4),
                         r["lpips_grade"], round(r["lpips_points"], 4),
                         None if r["mse"] is None else round(r["mse"], 6),
                         None if r["psnr"] is None else round(r["psnr"], 4),
                         r["psnr_grade"], round(r["psnr_points"], 4),
                         round(r["total"], 6)])
    write_json(Path(a.out) / "result.json", {"benchmark": MANIFEST["name"], "judges": judges, "board": board, "per_item": rows})

    pct = lambda x: "-" if x is None else f"{100 * x:.1f}"  # noqa: E731
    print(f"\n综合分 {100 * board['total']:.2f}   画面分 {100 * board['picture']:.2f}（折算 {50 * board['picture']:.2f}/50）   "
          f"LPIPS 分 {board['lpips_points']:.2f}/25   PSNR 分 {board['psnr_points']:.2f}/25")
    print(f"LPIPS 0..9 档：{'/'.join(map(str, board['lpips_grade_counts']))}")
    print(f"PSNR  0..9 档：{'/'.join(map(str, board['psnr_grade_counts']))}")
    print("维度    " + "  ".join(f"{d} {pct(board['dims'][d])}" for d in PIC_KEYS))
    print(f"题数 {board['items']}，门槛失败 {board['gate_fails']}，未评完 {board['incomplete']}")
    if board["incomplete"]:
        print("注意：未评完的题按 0 分计，会把分数拉低。把各步重跑一遍，直到未评完为 0 或不再减少。")
    if len(items) != MANIFEST["counts"]["items"]:
        print(f"注意：只算了 {len(items)} 题，不是完整的 {MANIFEST['counts']['items']} 题，不能和基线比。")
    # The frozen leaderboard already stores total points out of 100.
    baseline = read_json(PKG / "baseline" / "leaderboard.json", {}).get("board", [])
    if baseline:
        print("\n冻结基线（综合分 / 画面分 / LPIPS / PSNR）")
        for b in baseline:
            print(f"  {b['rank']}. {b['model']:<22} {b['total']:5.1f} / {50 * b['picture']:5.1f} / "
                  f"{b['lpips_points']:4.1f} / {b['psnr_points']:4.1f}")
    print(f"\n明细：{Path(a.out) / 'scores.csv'}，{Path(a.out) / 'result.json'}")


# ------------------------------------------------------------------ 自检
SELFTEST_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">'
                '<rect width="400" height="300" fill="#f4efe6"/><circle cx="120" cy="150" r="80" fill="#d9480f"/>'
                '<path d="M220 60 L380 60 L300 240 Z" fill="#1c7ed6" stroke="#0b3d91" stroke-width="6"/>'
                '{text}</svg>')
SELFTEST_TEXT = ('<text x="20" y="40" font-size="28" font-family="sans-serif">测试 Test 123</text>'
                 '<text x="20" y="285" font-size="24" font-family="serif">宋体 Serif</text>')
SELFTEST_RENDER_SHA256 = "2fe398334a898d2ac93b856e53f70cd4ca32a562ff11c4cc655a174a21bfd262"      # 基线环境里上面这张图渲染出来的像素的 sha256
SELFTEST_LPIPS = 0.8008501529693604                    # 基线环境里题库前两张原图之间的 LPIPS 距离
SELFTEST_MSE = 0.09788150828907953                     # 基线环境里题库前两张原图之间的 MSE


def missing_files():
    return [f for f in MANIFEST["files"] if not (PKG / f).is_file()]


def incomplete_hint(names):
    by = Counter(n.split("/")[0] for n in names)
    return (f"在 {PKG} 下缺少 {len(names)} 个文件（"
            + "，".join(f"{k} {v} 个" for k, v in by.most_common())
            + "）。请按 README.md 准备评测数据，或用 python examples/demo.py 运行合成示例。")


def step_check(a):
    """在本地检查依赖、文件、渲染和相似度。"""
    import importlib
    import importlib.metadata as md
    bad, warn = [], []

    def line(ok, name, detail=""):
        print({True: "[ 好 ]", False: "[失败]", None: "[注意]"}[ok] + f" {name}" + (f"：{detail}" if detail else ""), flush=True)
        (bad if ok is False else warn if ok is None else []).append(name)

    # 1. Python 和依赖库
    line(sys.version_info >= (3, 10), "Python", sys.version.split()[0] + "（需要 3.10 及以上）")
    for mod, dist, want in (("resvg_py", "resvg_py", "0.5.0"), ("lxml", "lxml", None), ("PIL", "Pillow", "11.3.0"),
                            ("numpy", "numpy", None), ("scipy", "scipy", None), ("tqdm", "tqdm", None),
                            ("torch", "torch", None), ("torchvision", "torchvision", None)):
        try:
            m = importlib.import_module(mod)
        except ImportError as e:
            line(False, f"依赖库 {dist}", f"没有装（{e}）。pip install -r requirements.txt")
            continue
        try:
            ver = md.version(dist)
        except md.PackageNotFoundError:
            ver = str(getattr(m, "__version__", "未知"))
        if want is None or ver == want:
            line(True, f"依赖库 {dist}", ver)
        elif dist == "resvg_py":
            line(False, f"依赖库 {dist}", f"{ver}，基线用的是 {want}，渲染结果会不同")
        else:
            line(None, f"依赖库 {dist}", f"{ver}，基线用的是 {want}（缩放结果有细微差别，LPIPS 距离会差到 0.001 左右）")

    # 2. 发布包文件：一个不少，内容没变
    for name, expected in MANIFEST["prompts"].items():
        line(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name)
    lost = missing_files()
    if lost:
        line(False, "发布包文件", incomplete_hint(lost))
        for f in lost[:10]:
            print("         缺 " + f)
        if len(lost) > 10:
            print(f"         …… 共 {len(lost)} 个")
    changed = []
    for f, digest in {**MANIFEST["files"], **MANIFEST["optional_files"]}.items():
        if (PKG / f).is_file():
            h = hashlib.sha256()
            with (PKG / f).open("rb") as fh:
                for block in iter(lambda: fh.read(1 << 20), b""):
                    h.update(block)
            if h.hexdigest() != digest:
                changed.append(f)
    if changed:
        line(False, "发布包文件内容", f"{len(changed)} 个文件和 manifest.json 记的 sha256 不一致（下载损坏或被改过）：{changed[:5]}")
    if not lost and not changed:
        n = Counter(f.split("/")[0] for f in MANIFEST["files"])
        line(True, "发布包文件", f"{len(MANIFEST['files'])} 个文件齐全、sha256 一致（原图 {n['images']}，题权 {n['rubrics']}）")

    if lost or changed:
        sys.exit("资源校验未通过，未加载权重或调用任何接口。")
    # 3. 渲染
    try:
        img = render(SELFTEST_SVG.format(text=SELFTEST_TEXT))
        blank = render(SELFTEST_SVG.format(text=""))
        if img.size != (1024, 768):
            line(False, "渲染", f"尺寸 {img.size}，应为 (1024, 768)")
        elif img.tobytes() == blank.tobytes():
            line(False, "渲染", "文字没有画出来：fonts/ 里的字体没有用上")
        elif hashlib.sha256(img.tobytes()).hexdigest() == SELFTEST_RENDER_SHA256:
            line(True, "渲染", "和基线环境逐像素一致")
        else:
            line(None, "渲染", "能渲染，但和基线环境不逐像素一致（系统或 CPU 架构不同时可能出现），分数可能有细微差别")
    except Exception as e:  # noqa: BLE001
        line(False, "渲染", repr(e)[:300])

    # 4. LPIPS 和 MSE
    items = read_json(PKG / "items.json") or []
    try:
        d, m = similarity_fn()(PKG / items[0]["image"], PKG / items[1]["image"], items[0]["W"], items[0]["H"])
        gap = abs(d - SELFTEST_LPIPS)
        if gap < 1e-5:
            line(True, "LPIPS", f"{d:.6f}，和基线环境一致")
        elif gap < 5e-3:
            line(None, "LPIPS", f"{d:.6f}，基线环境是 {SELFTEST_LPIPS:.6f}，差 {gap:.1e}（Pillow 不是 11.3.0 时会这样；"
                                "只有相似度正好卡在 50~90 分档线附近的作品会差一档）")
        else:
            line(False, "LPIPS", f"{d:.6f}，基线环境是 {SELFTEST_LPIPS:.6f}，差得太多")
        mgap = abs(m - SELFTEST_MSE)
        if mgap < 1e-6:
            line(True, "MSE / PSNR", f"MSE={m:.6f}（PSNR={psnr_of(m):.2f} dB），和基线环境一致")
        elif mgap < 1e-3:
            line(None, "MSE / PSNR", f"MSE={m:.6f}，基线环境是 {SELFTEST_MSE:.6f}，差 {mgap:.1e}（Pillow 版本差异所致）")
        else:
            line(False, "MSE / PSNR", f"MSE={m:.6f}，基线环境是 {SELFTEST_MSE:.6f}，差得太多")
    except (Exception, SystemExit) as e:  # noqa: BLE001
        line(False, "LPIPS / MSE", str(e)[:300])

    print()
    if bad:
        sys.exit(f"自检没有通过：{len(bad)} 项失败（{'、'.join(bad)}）")
    print("自检通过" + (f"，有 {len(warn)} 项要注意" if warn else "") + "。")


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 allow_abbrev=False)
    sub = ap.add_subparsers(dest="step", required=True)

    def add(name, **kw):
        p = sub.add_parser(name, allow_abbrev=False, **kw)
        p.add_argument("--out", required=True, help="模型结果目录")
        p.add_argument("--limit", type=int, default=None, help="只跑前 N 题")
        p.add_argument("--ids", default="", help="只跑指定题号，逗号分隔")
        return p

    sub.add_parser("check", help="本地自检依赖、资源、渲染和图像指标")
    p = add("work", help="指令模板和默认长提示词生成 SVG，检查门槛并渲染")
    p.add_argument("--base-url", required=True, help="Chat Completions 服务地址，到 /v1 为止")
    p.add_argument("--model", required=True, help="被评模型名称")
    p.add_argument("--api-key-env", default="OPENAI_API_KEY", help="密钥所在的环境变量名")
    p.add_argument("--tokens-param", choices=TOKEN_FIELDS, default="max_tokens")
    p.add_argument("--timeout", type=int, default=TIMEOUT["work"], help="单次请求超时秒数")
    p.add_argument("--workers", type=int, default=8, help="并发数")
    p.add_argument("--no-stream", action="store_true", help="服务仅支持非流式回复时使用")
    p = add("judge", help="5 位裁判逐题判 true / false")
    p.add_argument("--judges", required=True, help="裁判的接口配置，格式见 eval/judges.example.json")
    p.add_argument("--exclude-judge", choices=SEATS, default="", help="被评的模型本身是裁判之一时，写它的裁判名：作者不评自己")
    add("lpips", help="原图和渲染图同时算 LPIPS 和像素级 MSE/PSNR")
    add("similarity", help="同 lpips：同时算 LPIPS 和像素级 MSE/PSNR")
    add("mse", help="只算像素级 MSE/PSNR（不依赖 torch，适合补算）")
    add("score", help="合并成综合分（50 画面 + 25 LPIPS + 25 PSNR）")
    return ap


def main():
    ap = build_parser()
    a = ap.parse_args()
    for option in ("limit", "workers", "timeout"):
        if getattr(a, option, None) is not None and getattr(a, option) < 1:
            ap.error(f"--{option.replace('_', '-')} 必须为正整数")
    if a.step != "check":
        out = Path(a.out).resolve()
        if PKG == out or PKG in out.parents:
            ap.error("请将结果保存在数据目录以外。")
        missing = missing_files()
        if missing:
            sys.exit(incomplete_hint(missing))
        if a.step != "work":
            require_standard_run(out)
    {"check": step_check, "work": step_work, "judge": step_judge,
     "lpips": step_lpips, "similarity": step_lpips, "mse": step_mse, "score": step_score}[a.step](a)


if __name__ == "__main__":
    main()
