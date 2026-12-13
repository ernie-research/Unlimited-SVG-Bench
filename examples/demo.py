"""Render two synthetic cases with two known changes, then measure real MSE / PSNR."""
import argparse
import csv
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval import evaluate as ev  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "demo")
    out = parser.parse_args().out.resolve()
    if out.exists() and not (out / ".usvg-demo").is_file():
        parser.error("Choose a new directory for the demo.")
    out.mkdir(parents=True, exist_ok=True)
    (out / ".usvg-demo").touch()
    data = out / "data"
    (data / "images").mkdir(parents=True, exist_ok=True)
    items, answers = [], {}
    for n, name in enumerate(("harbor", "orbit"), 1):
        svg = (ROOT / "examples" / (name + ".svg")).read_text(encoding="utf-8")
        source = ev.render(svg, long_side=720)
        file = f"images/{name}.png"
        source.save(data / file)
        items.append(dict(id=name, order=n, category="art", source="gen", image=file,
                          W=source.width, H=source.height))
        detail = "ripples" if name == "harbor" else "stars"
        versions = {"recolor": svg.replace("#ff9860", "#48aacc").replace("#f46848", "#48aacc"),
                    "simplify": svg.replace(f'id="{detail}"', f'id="{detail}" opacity="0"')}
        answers[ev.image_part(data / file)["image_url"]["url"]] = versions
    ev.write_json(data / "items.json", items)
    ev.PKG = data

    def reply(url, headers, body, timeout, stream):
        image, prompt = body["messages"][0]["content"]
        assert prompt["text"] == ev.WORK_PROMPT.format(W=720, H=400, budget=ev.WORK_TOKENS)
        svg = answers[image["image_url"]["url"]][body["model"]]
        return {"choices": [{"message": {"content": svg}, "finish_reason": "stop"}]}

    for variant in ("recolor", "simplify"):
        run = out / "runs" / variant
        args = SimpleNamespace(out=run, limit=None, ids="", base_url="https://model.invalid/v1",
                               model=variant, api_key_env="OPENAI_API_KEY", tokens_param="max_tokens",
                               timeout=30, no_stream=True, workers=1)
        with patch.object(ev, "auth_headers", return_value={}), patch.object(ev, "_post", side_effect=reply):
            ev.step_work(args)
        ev.step_mse(args)
        with (run / "mse.csv").open(encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != len(items):
            raise RuntimeError("Demo rendering failed")
        for row in rows:
            print(f"{variant:10} {row['id']:8} PSNR {float(row['psnr']):.2f} dB")
    print("Synthetic examples only. No judges, LPIPS or benchmark totals.")


if __name__ == "__main__":
    main()
