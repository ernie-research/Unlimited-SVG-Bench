<p align="center">
  <a href="https://github.com/baidu/Unlimited-SVG"><img src="docs/assets/logo.png" width="34%" align="middle" alt="Baidu | ERNIE" /></a>
  &emsp;
  <a href="https://unlimited-svg.github.io/#case-gallery"><img src="docs/assets/unlimited-logo.jpg" width="13%" align="middle" alt="Unlimited SVG" /></a>
</p>

<h1 align="center">Unlimited SVG Bench</h1>

<p align="center">
  <a href="https://arxiv.org/pdf/2612.24780"><img src="docs/assets/paper-badge.svg" height="26" alt="Technical report · arXiv:2612.24780" /></a>
  <a href="https://github.com/ernie-research/Unlimited-SVG-Bench"><img src="docs/assets/code-badge.svg" height="26" alt="Code · GitHub · ernie-research" /></a>
  <a href="https://huggingface.co/datasets/ernie-research/Unlimited-SVG-Bench"><img src="docs/assets/dataset-badge.svg" height="26" alt="Dataset · Hugging Face · ernie-research" /></a>
</p>

<p align="center">
  <a href="https://github.com/baidu/Unlimited-SVG"><img src="docs/assets/model-code-badge.svg" height="26" alt="GitHub · Model code · baidu/Unlimited-SVG" /></a>
  <a href="https://huggingface.co/baidu/Unlimited-SVG"><img src="docs/assets/model-badge.svg" height="26" alt="Hugging Face · Model · baidu/Unlimited-SVG" /></a>
  <a href="https://modelscope.cn/models/baidu/Unlimited-SVG"><img src="docs/assets/modelscope-badge.svg" height="26" alt="ModelScope · Model · baidu/Unlimited-SVG" /></a>
</p>

<p align="center">
  <a href="https://unlimited-svg.github.io/"><img src="docs/assets/blog-badge.svg" height="26" alt="Blog · Unlimited SVG" /></a>
  <a href="https://x.com/Baidu_Inc"><img src="docs/assets/twitter-badge.svg" height="26" alt="Twitter · Baidu Inc. (@Baidu_Inc)" /></a>
  <a href="https://trendshift.io/repositories/390540"><img src="docs/assets/trendshift-badge.svg" height="26" alt="Trendshift · baidu/Unlimited-SVG" /></a>
</p>

<p align="center"><strong>Image-to-SVG evaluation</strong> &nbsp;·&nbsp; 500 images &nbsp;·&nbsp; 4 groups &nbsp;·&nbsp; 15 categories &nbsp;·&nbsp; 22,796 scored checks</p>

<p align="center">
  <a href="README.zh-CN.md">简体中文</a> ·
  <a href="#news">News</a> ·
  <a href="#benchmark-examples">Examples</a> ·
  <a href="#benchmark-overview">Overview</a> ·
  <a href="#results">Results</a> ·
  <a href="#scoring">Scoring</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#evaluation">Evaluation</a> ·
  <a href="#citation">Citation</a>
</p>

Unlimited SVG Bench measures how faithfully a model redraws a reference image as a standalone SVG. Each image has its own visual checks, from the number of windows on a building to the direction of arrows in a diagram.

## News

- **2026-12-16** · The [Unlimited SVG team](https://github.com/baidu/Unlimited-SVG#release) introduced Unlimited SVG Bench. It uses 22,796 questions to check how faithfully models redraw 500 images across 15 categories.
- **2026-12-16** · Our [technical report](https://arxiv.org/pdf/2612.24780) is available on [arXiv](https://arxiv.org/abs/2612.24780). Section 4 explains how five models helped build the rubrics and score SVG reconstructions.
- **2026-12-13** · Unlimited SVG Bench pairs [500 images and their rubrics](https://huggingface.co/datasets/ernie-research/Unlimited-SVG-Bench) with [evaluation code](https://github.com/ernie-research/Unlimited-SVG-Bench). Explore [results for eight models](#results) and [five visual comparisons](#benchmark-examples).
- **2026-12-01** · [AK](https://x.com/_akhaliq) and Hugging Face released an [interactive demo](https://huggingface.co/spaces/akhaliq/Unlimited-SVG-ZeroGPU). Upload an image to try Unlimited SVG in your browser.
- **2026-12-01** · The [ModelScope community](https://github.com/modelscope) made Unlimited SVG available on [ModelScope](https://modelscope.cn/models/baidu/Unlimited-SVG).
- **2026-12-01** · We released [Unlimited SVG](https://github.com/baidu/Unlimited-SVG), a model that redraws images as editable SVGs with 0.5B active parameters per token. Download the weights from [Hugging Face](https://huggingface.co/baidu/Unlimited-SVG) or explore examples on the [project blog](https://unlimited-svg.github.io/).

## Benchmark examples

The top row shows the reference image and the three highest-scoring redraws. The second row shows ranks 4–8. Scores are out of 100.

<a href="docs/assets/vehicle-012-comparison.svg"><img src="docs/assets/vehicle-012-comparison.svg" width="100%" alt="Race day (vehicle-012) · Scores out of 100 · GPT-6.2-Astra 70.43, Gemini-4-Carbon 69.40, Unlimited-SVG 68.81, Claude-Opus-5-5 47.22, Qwen4-Max 37.79, Kimi-K3.1-Pro 32.52, GLM-5.4 27.54, DeepSeek-V4.1-Flash 16.22" /></a>

<a id="art-075"></a>

<a href="docs/assets/art-075-comparison.svg"><img src="docs/assets/art-075-comparison.svg" width="100%" alt="Fishing in the mist (art-075) · Scores out of 100 · GPT-6.2-Astra 71.77, Gemini-4-Carbon 71.22, Unlimited-SVG 65.33, Qwen4-Max 38.35, Claude-Opus-5-5 36.27, Kimi-K3.1-Pro 36.01, GLM-5.4 28.55, DeepSeek-V4.1-Flash 20.31" /></a>

<details>
<summary>Glacial lake · nature-027</summary>

<a href="docs/assets/nature-027-comparison.svg"><img src="docs/assets/nature-027-comparison.svg" width="100%" alt="Glacial lake (nature-027) · Scores out of 100 · GPT-6.2-Astra 65.76, Unlimited-SVG 63.71, Gemini-4-Carbon 63.21, Claude-Opus-5-5 40.18, GLM-5.4 30.80, Kimi-K3.1-Pro 30.76, Qwen4-Max 29.24, DeepSeek-V4.1-Flash 25.96" /></a>

</details>

<details>
<summary>Holiday lettering · wordart-070</summary>

<a href="docs/assets/wordart-070-comparison.svg"><img src="docs/assets/wordart-070-comparison.svg" width="100%" alt="Holiday lettering (wordart-070) · Scores out of 100 · GPT-6.2-Astra 90.42, Unlimited-SVG 87.91, Gemini-4-Carbon 85.05, Claude-Opus-5-5 56.99, Qwen4-Max 49.26, GLM-5.4 44.53, Kimi-K3.1-Pro 39.66, DeepSeek-V4.1-Flash 29.00" /></a>

</details>

<details>
<summary>Cross section · design-015</summary>

<a href="docs/assets/design-015-comparison.svg"><img src="docs/assets/design-015-comparison.svg" width="100%" alt="Cross section (design-015) · Scores out of 100 · Gemini-4-Carbon 93.02, GPT-6.2-Astra 90.54, Unlimited-SVG 90.05, GLM-5.4 72.38, Qwen4-Max 68.19, Kimi-K3.1-Pro 59.06, Claude-Opus-5-5 51.74, DeepSeek-V4.1-Flash 36.66" /></a>

</details>

After cloning the repository, open `examples/compare.html` in your browser to switch between the eight models and drag the divider across each image.

<a id="image-categories"></a>

## Benchmark overview

The [dataset manifest](manifest.json) lists **425 real images** and **75 generated images**. The outer ring gives each of the 15 categories equal space. The inner ring shows the four groups. The bars rank eight models by mean score across all 500 images, with separate colors for visual checks, LPIPS and PSNR.

<p align="center">
  <a href="docs/assets/overview.svg"><img src="docs/assets/overview.svg" width="100%" alt="Four groups and 15 image categories. Overall scores for eight models on 500 images, with separate visual, LPIPS and PSNR points." /></a>
</p>

## Results

All eight models completed all 500 images. **Unlimited-SVG** ranks third overall at **68.59** and second in both LPIPS and PSNR points. The table reports points after [scoring](SCORING.md). Higher is better in every score column.

| Rank | Model | Total /100 | 95% CI | Visual /50 | LPIPS /25 | PSNR /25 |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: |
| 1 | GPT-6.2-Astra | **77.67** | 76.61–78.71 | 42.49 | **19.20** | **15.98** |
| 2 | Gemini-4-Carbon | 76.39 | 75.48–77.28 | **44.02** | 18.17 | 14.19 |
| 3 | Unlimited-SVG | 68.59 | 67.55–69.67 | 35.46 | 18.22 | 14.92 |
| 4 | Claude-Opus-5-5 | 46.62 | 45.02–48.18 | 22.52 | 13.24 | 10.86 |
| 5 | Qwen4-Max | 45.79 | 44.17–47.40 | 22.04 | 13.49 | 10.25 |
| 6 | GLM-5.4 | 38.93 | 37.25–40.61 | 18.75 | 10.92 | 9.26 |
| 7 | Kimi-K3.1-Pro | 34.51 | 33.20–35.84 | 16.24 | 9.76 | 8.52 |
| 8 | DeepSeek-V4.1-Flash | 26.59 | 25.65–27.59 | 8.46 | 9.56 | 8.57 |

The **95% confidence interval (CI)** shows how sensitive each mean score is to the mix of images. We resampled the 500 images with replacement 5,000 times, keeping each model’s output and scores fixed.

<details>
<summary>Visual pass rates by dimension (%)</summary>

| Model | Attributes | Layout | Relations | Scene | Actions |
| :--- | ---: | ---: | ---: | ---: | ---: |
| GPT-6.2-Astra | 79.2 | **93.4** | 85.7 | 79.8 | 89.0 |
| Gemini-4-Carbon | **84.4** | 92.8 | **89.7** | **84.2** | **90.1** |
| Unlimited-SVG | 60.8 | 87.0 | 67.5 | 66.4 | 74.3 |
| Claude-Opus-5-5 | 30.8 | 72.7 | 47.6 | 29.5 | 42.4 |
| Qwen4-Max | 32.9 | 72.2 | 43.1 | 26.3 | 42.4 |
| GLM-5.4 | 29.5 | 47.6 | 41.8 | 28.5 | 37.0 |
| Kimi-K3.1-Pro | 25.5 | 41.6 | 36.0 | 26.2 | 31.9 |
| DeepSeek-V4.1-Flash | 13.2 | 20.3 | 18.9 | 17.2 | 16.4 |

</details>

<details>
<summary>Category scores for the top three models overall</summary>

| Category | Images | GPT-6.2-Astra | Gemini-4-Carbon | Unlimited-SVG |
| :--- | ---: | ---: | ---: | ---: |
| Architecture | 74 | 71.18 | **71.48** | 61.00 |
| Portraits | 71 | 72.01 | **72.48** | 63.54 |
| Complex scenes | 60 | **73.43** | 72.72 | 62.40 |
| Infographics | 40 | **92.90** | 87.84 | 75.36 |
| Nature | 37 | 65.35 | **68.15** | 64.47 |
| Fine art | 37 | **72.28** | 71.65 | 62.03 |
| Diagrams | 34 | **93.51** | 88.15 | 85.44 |
| Animals | 33 | **77.41** | 75.81 | 66.47 |
| Anime | 24 | **72.83** | 67.96 | 62.95 |
| Products | 24 | 88.35 | **88.65** | 80.23 |
| Documents | 20 | **92.53** | 88.86 | 89.22 |
| Vehicles | 17 | **74.88** | 72.43 | 67.55 |
| Technical drawings | 14 | **89.28** | 88.35 | 79.01 |
| Icons and logos | 9 | **89.20** | 86.22 | 84.78 |
| Word art | 6 | 77.36 | 71.56 | **82.67** |

</details>

## Scoring

| Metric | Measure | Points |
| --- | --- | ---: |
| Visual checks | Judges check attributes, actions, layout, scene and relations. | 50 |
| LPIPS ↓ | Distance between visual features. | 25 |
| PSNR ↑ | Peak signal-to-noise ratio from RGB pixel error, in dB. | 25 |

Of 43,136 visual checks, **22,796** contribute to the score. Five judges evaluate each image. If the model under test is a judge, the other four evaluate its work. The final score averages all [500 images](manifest.json). Invalid SVGs, rendering failures and incomplete cases score zero.

## Quick start

Run the offline demo with Python 3.10+ and Bash from the repository root.

```bash
python -m pip install -r requirements-demo.txt
python examples/demo.py
python viewer/server.py --data-dir demo/data --runs-dir demo/runs
```

Open the URL printed in your terminal to compare two synthetic cases and inspect PSNR.

## Evaluation

### Data

Download the [dataset](https://huggingface.co/datasets/ernie-research/Unlimited-SVG-Bench) and run the resource installer from the repository root. The installer fetches four fonts and the LPIPS files from their upstream sources, then checks their SHA-256 hashes. Extracting the fonts requires `dpkg-deb`.

```bash
python -m pip install -r requirements.txt huggingface_hub
export USVG_DATA_DIR="$PWD/data"
hf download ernie-research/Unlimited-SVG-Bench --repo-type dataset --local-dir "$USVG_DATA_DIR"
python tools/fetch_resources.py --data-dir "$USVG_DATA_DIR"
python eval/evaluate.py check
```

### Model and judges

[Evaluation protocol](docs/EXPERIMENTS.md)

The model uses its chat template and the [default long prompt](prompts/work_prompt.txt) with a 64,000-token output limit. Set `MODEL_BASE_URL` (ending in `/v1`), `MODEL_NAME` and `OPENAI_API_KEY` for your Chat Completions endpoint.

```bash
cp -n eval/judges.example.json eval/judges.json
```

In `eval/judges.json`, set each judge’s endpoint, model and key environment variable name (`api_key_env`). If the model under test is a judge, pass its seat to `judge --exclude-judge`.

### Run

Use the first five images for a trial. For the full benchmark, replace the first line with `RUN=(--out runs/my-model-full)`.

```bash
RUN=(--out runs/my-model --limit 5)

python eval/evaluate.py work "${RUN[@]}" \
  --base-url "$MODEL_BASE_URL" --model "$MODEL_NAME"
python eval/evaluate.py lpips "${RUN[@]}"
python eval/evaluate.py judge "${RUN[@]}" --judges eval/judges.json
python eval/evaluate.py score "${RUN[@]}"
```

### View a run

The run directory contains SVGs and renderings in `items/`, per-image scores in `scores.csv` and the summary in `result.json`.

```bash
python viewer/server.py
```

Open the URL printed in your terminal. See the [viewer guide](viewer/README.md) for filters and keyboard shortcuts.

## Citation

If you use Unlimited SVG Bench in your research, please cite our [technical report](https://arxiv.org/abs/2612.24780).

```bibtex
@misc{liu2026unlimitedsvgworkstrace,
      title={Unlimited SVG Works: Trace On - Projection of Visual Worlds into SVG-Anything},
      author={Fanfan Liu and Youyang Yin and Mingxin Huang and Jinyue Chen and Xin Zhao and Kangheng Lin and Yichen Zhang and Zefeng Zhang and Shuaiyi Nie and Zhenyu Zhang and YY},
      year={2026},
      eprint={2612.24780},
      archivePrefix={arXiv},
      primaryClass={cs.CV},
      url={https://arxiv.org/abs/2612.24780},
}
```
