<p align="center">
  <a href="https://github.com/baidu/Unlimited-SVG"><img src="docs/assets/logo.png" width="34%" align="middle" alt="Baidu | ERNIE" /></a>
  &emsp;
  <a href="https://unlimited-svg.github.io/#case-gallery"><img src="docs/assets/unlimited-logo.jpg" width="13%" align="middle" alt="Unlimited SVG" /></a>
</p>

<h1 align="center">Unlimited SVG Bench</h1>

<p align="center">
  <a href="https://arxiv.org/pdf/2612.24780"><img src="docs/assets/paper-badge.svg" height="26" alt="技术报告 · arXiv:2612.24780" /></a>
  <a href="https://github.com/ernie-research/Unlimited-SVG-Bench"><img src="docs/assets/code-badge.svg" height="26" alt="代码 · GitHub · ernie-research" /></a>
  <a href="https://huggingface.co/datasets/ernie-research/Unlimited-SVG-Bench"><img src="docs/assets/dataset-badge.svg" height="26" alt="数据集 · Hugging Face · ernie-research" /></a>
</p>

<p align="center">
  <a href="https://github.com/baidu/Unlimited-SVG"><img src="docs/assets/model-code-badge.svg" height="26" alt="GitHub · 模型代码 · baidu/Unlimited-SVG" /></a>
  <a href="https://huggingface.co/baidu/Unlimited-SVG"><img src="docs/assets/model-badge.svg" height="26" alt="Hugging Face · 模型 · baidu/Unlimited-SVG" /></a>
  <a href="https://modelscope.cn/models/baidu/Unlimited-SVG"><img src="docs/assets/modelscope-badge.svg" height="26" alt="ModelScope · 模型 · baidu/Unlimited-SVG" /></a>
</p>

<p align="center">
  <a href="https://unlimited-svg.github.io/"><img src="docs/assets/blog-badge.svg" height="26" alt="博客 · Unlimited SVG" /></a>
  <a href="https://x.com/Baidu_Inc"><img src="docs/assets/twitter-badge.svg" height="26" alt="Twitter · 百度 (@Baidu_Inc)" /></a>
  <a href="https://trendshift.io/repositories/390540"><img src="docs/assets/trendshift-badge.svg" height="26" alt="Trendshift · baidu/Unlimited-SVG 模型仓库" /></a>
</p>

<p align="center"><strong>图像转 SVG 评测</strong> &nbsp;·&nbsp; 500 张图 &nbsp;·&nbsp; 4&nbsp;大类 &nbsp;·&nbsp; 15&nbsp;个子类 &nbsp;·&nbsp; 22,796 个计分项</p>

<p align="center">
  <a href="README.md">English</a> ·
  <a href="#最新动态">最新动态</a> ·
  <a href="#评测示例">评测示例</a> ·
  <a href="#评测概览">评测概览</a> ·
  <a href="#评测结果">评测结果</a> ·
  <a href="#评分">评分</a> ·
  <a href="#快速体验">快速体验</a> ·
  <a href="#评测模型">评测模型</a> ·
  <a href="#引用">引用</a>
</p>

Unlimited SVG Bench 评测模型将原图重绘为独立 SVG 的能力。每张图都有专属的检查项，例如建筑的窗户数量、示意图中的箭头方向。

## 最新动态

- **2026-12-16** · [Unlimited SVG 团队](https://github.com/baidu/Unlimited-SVG#release)正式介绍了 Unlimited SVG Bench。基准覆盖 15 个类别的 500 张图片，通过 22,796 个问题评估 SVG 对原图细节的还原程度。
- **2026-12-16** · [技术报告](https://arxiv.org/pdf/2612.24780)已在 [arXiv](https://arxiv.org/abs/2612.24780) 发布。第 4 节介绍了五个模型如何共同制定逐图评分规则并评估 SVG 重绘结果。
- **2026-12-13** · Unlimited SVG Bench 提供[评测代码](https://github.com/ernie-research/Unlimited-SVG-Bench)和 [500 张题图及逐题评分规则](https://huggingface.co/datasets/ernie-research/Unlimited-SVG-Bench)。查看 [8 个模型的成绩](#评测结果)和 [5 组案例对比](#评测示例)。
- **2026-12-01** · [AK](https://x.com/_akhaliq) 与 Hugging Face 推出了[在线演示](https://huggingface.co/spaces/akhaliq/Unlimited-SVG-ZeroGPU)，上传图片即可体验图像转 SVG。
- **2026-12-01** · [ModelScope 社区](https://github.com/modelscope)将 Unlimited SVG 上架至 [ModelScope](https://modelscope.cn/models/baidu/Unlimited-SVG)。
- **2026-12-01** · [Unlimited SVG](https://github.com/baidu/Unlimited-SVG) 模型发布，每个词元仅激活 5 亿个参数，可将图片重绘为可编辑的 SVG。可从 [Hugging Face](https://huggingface.co/baidu/Unlimited-SVG) 下载权重，在[项目博客](https://unlimited-svg.github.io/)查看示例。

## 评测示例

上排展示题名、原图和单题得分最高的三个模型，下排展示第 4 至 8 名。满分 100 分。

**赛道摩托**

<a href="docs/assets/vehicle-012-comparison.svg"><img src="docs/assets/vehicle-012-comparison.svg" width="100%" alt="赛道摩托 (vehicle-012) · 模型得分 · GPT-6.2-Astra 70.43, Gemini-4-Carbon 69.40, Unlimited-SVG 68.81, Claude-Opus-5-5 47.22, Qwen4-Max 37.79, Kimi-K3.1-Pro 32.52, GLM-5.4 27.54, DeepSeek-V4.1-Flash 16.22" /></a>

<a id="zh-art-075"></a>

**晨雾渔人**

<a href="docs/assets/art-075-comparison.svg"><img src="docs/assets/art-075-comparison.svg" width="100%" alt="晨雾渔人 (art-075) · 模型得分 · GPT-6.2-Astra 71.77, Gemini-4-Carbon 71.22, Unlimited-SVG 65.33, Qwen4-Max 38.35, Claude-Opus-5-5 36.27, Kimi-K3.1-Pro 36.01, GLM-5.4 28.55, DeepSeek-V4.1-Flash 20.31" /></a>

<details>
<summary>雪山湖泊 · nature-027</summary>

<a href="docs/assets/nature-027-comparison.svg"><img src="docs/assets/nature-027-comparison.svg" width="100%" alt="雪山湖泊 (nature-027) · 模型得分 · GPT-6.2-Astra 65.76, Unlimited-SVG 63.71, Gemini-4-Carbon 63.21, Claude-Opus-5-5 40.18, GLM-5.4 30.80, Kimi-K3.1-Pro 30.76, Qwen4-Max 29.24, DeepSeek-V4.1-Flash 25.96" /></a>

</details>

<details>
<summary>节日花体字 · wordart-070</summary>

<a href="docs/assets/wordart-070-comparison.svg"><img src="docs/assets/wordart-070-comparison.svg" width="100%" alt="节日花体字 (wordart-070) · 模型得分 · GPT-6.2-Astra 90.42, Unlimited-SVG 87.91, Gemini-4-Carbon 85.05, Claude-Opus-5-5 56.99, Qwen4-Max 49.26, GLM-5.4 44.53, Kimi-K3.1-Pro 39.66, DeepSeek-V4.1-Flash 29.00" /></a>

</details>

<details>
<summary>机械剖面图 · design-015</summary>

<a href="docs/assets/design-015-comparison.svg"><img src="docs/assets/design-015-comparison.svg" width="100%" alt="机械剖面图 (design-015) · 模型得分 · Gemini-4-Carbon 93.02, GPT-6.2-Astra 90.54, Unlimited-SVG 90.05, GLM-5.4 72.38, Qwen4-Max 68.19, Kimi-K3.1-Pro 59.06, Claude-Opus-5-5 51.74, DeepSeek-V4.1-Flash 36.66" /></a>

</details>

克隆仓库后，用浏览器打开 `examples/compare.html`，即可切换 8 个模型，拖动分隔线查看原图与重绘细节。

<a id="图片类别"></a>

## 评测概览

[数据清单](manifest.json)列出 **425 张真实图**和 **75 张生成图**。外圈平分为 15 个子类，内圈按子类数量划分四大类。右图按 500 题的平均得分排列 8 个模型，三种颜色分别表示画面还原、LPIPS 和 PSNR 的得分。

<p align="center">
  <a href="docs/assets/overview-zh.svg"><img src="docs/assets/overview-zh.svg" width="100%" alt="4 大类、15 个子类与 8 个模型在 500 题上的综合排名及画面还原、LPIPS 和 PSNR 分项得分。" /></a>
</p>

## 评测结果

8 个模型均完成全部 500 题。**Unlimited-SVG** 综合分 **68.59**，排名第三，LPIPS 和 PSNR 两项得分均排名第二。下表展示[折算后](SCORING.md)的各项得分，分数越高越好。

| 排名 | 模型 | 综合分 /100 | 95% 置信区间 | 画面 /50 | LPIPS /25 | PSNR /25 |
| ---: | :--- | ---: | ---: | ---: | ---: | ---: |
| 1 | GPT-6.2-Astra | **77.67** | 76.61–78.71 | 42.49 | **19.20** | **15.98** |
| 2 | Gemini-4-Carbon | 76.39 | 75.48–77.28 | **44.02** | 18.17 | 14.19 |
| 3 | Unlimited-SVG | 68.59 | 67.55–69.67 | 35.46 | 18.22 | 14.92 |
| 4 | Claude-Opus-5-5 | 46.62 | 45.02–48.18 | 22.52 | 13.24 | 10.86 |
| 5 | Qwen4-Max | 45.79 | 44.17–47.40 | 22.04 | 13.49 | 10.25 |
| 6 | GLM-5.4 | 38.93 | 37.25–40.61 | 18.75 | 10.92 | 9.26 |
| 7 | Kimi-K3.1-Pro | 34.51 | 33.20–35.84 | 16.24 | 9.76 | 8.52 |
| 8 | DeepSeek-V4.1-Flash | 26.59 | 25.65–27.59 | 8.46 | 9.56 | 8.57 |

**95% 置信区间**反映平均分对题目构成的敏感程度。固定每题的模型输出和得分，从 500 题中有放回地抽取 500 题，重复 5,000 次，取平均分分布的第 2.5 和第 97.5 百分位数。

<details>
<summary>各画面维度通过率（%）</summary>

| 模型 | 属性 | 布局 | 关系 | 场景 | 动作 |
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
<summary>综合排名前三的模型在各类别的得分</summary>

| 类别 | 题数 | GPT-6.2-Astra | Gemini-4-Carbon | Unlimited-SVG |
| :--- | ---: | ---: | ---: | ---: |
| 建筑 | 74 | 71.18 | **71.48** | 61.00 |
| 人像 | 71 | 72.01 | **72.48** | 63.54 |
| 多物体场景 | 60 | **73.43** | 72.72 | 62.40 |
| 信息图表 | 40 | **92.90** | 87.84 | 75.36 |
| 自然风光 | 37 | 65.35 | **68.15** | 64.47 |
| 艺术绘画 | 37 | **72.28** | 71.65 | 62.03 |
| 示意图 | 34 | **93.51** | 88.15 | 85.44 |
| 动物 | 33 | **77.41** | 75.81 | 66.47 |
| 动漫 | 24 | **72.83** | 67.96 | 62.95 |
| 商品与静物 | 24 | 88.35 | **88.65** | 80.23 |
| 文本 | 20 | **92.53** | 88.86 | 89.22 |
| 交通工具 | 17 | **74.88** | 72.43 | 67.55 |
| 技术制图 | 14 | **89.28** | 88.35 | 79.01 |
| 图标与标志 | 9 | **89.20** | 86.22 | 84.78 |
| 艺术字 | 6 | 77.36 | 71.56 | **82.67** |

</details>

## 评分

| 指标 | 计算方式 | 满分 |
| --- | --- | ---: |
| 画面还原 | 视觉裁判逐项核对属性、动作、布局、场景和关系 | 50 |
| LPIPS ↓ | 计算原图与渲染图的感知距离 | 25 |
| PSNR ↑ | 根据 RGB 像素误差计算峰值信噪比，单位为 dB | 25 |

43,136 个画面判断项中有 **22,796 项**参与计分。每题由 5 位裁判评审。参评模型本身是裁判时，由其余 4 位评审。总分取[全部 500 题](manifest.json)的平均值。SVG 无效、渲染失败或未评完的题目计 0 分。

## 快速体验

使用 Python 3.10 或更高版本，在仓库根目录用 Bash 运行离线演示。

```bash
python -m pip install -r requirements-demo.txt
python examples/demo.py
python viewer/server.py --data-dir demo/data --runs-dir demo/runs
```

在浏览器中打开终端显示的地址，对比两组合成样例并查看 PSNR。

## 评测模型

### 数据

在仓库根目录下载[数据集](https://huggingface.co/datasets/ernie-research/Unlimited-SVG-Bench)，再运行资源安装脚本。脚本从上游下载 4 个字体及 LPIPS 所需文件，并逐项校验 SHA-256。解包字体需要 `dpkg-deb`。

```bash
python -m pip install -r requirements.txt huggingface_hub
export USVG_DATA_DIR="$PWD/data"
hf download ernie-research/Unlimited-SVG-Bench --repo-type dataset --local-dir "$USVG_DATA_DIR"
python tools/fetch_resources.py --data-dir "$USVG_DATA_DIR"
python eval/evaluate.py check
```

### 模型与裁判

[评测协议](docs/EXPERIMENTS.md)

评测使用模型的指令模板和[默认长提示词](prompts/work_prompt.txt)，输出上限为 64,000 token。为 Chat Completions 接口设置 `MODEL_BASE_URL`（以 `/v1` 结尾）、`MODEL_NAME` 和 `OPENAI_API_KEY`。

```bash
cp -n eval/judges.example.json eval/judges.json
```

在 `eval/judges.json` 中为每个裁判填写接口地址、模型名和密钥环境变量名（`api_key_env`）。若被评模型也是裁判，使用 `judge --exclude-judge` 指定需要回避的席位。

### 运行

下面的命令先跑 5 题。评测全部题目时，将第一行改为 `RUN=(--out runs/my-model-full)`。

```bash
RUN=(--out runs/my-model --limit 5)

python eval/evaluate.py work "${RUN[@]}" \
  --base-url "$MODEL_BASE_URL" --model "$MODEL_NAME"
python eval/evaluate.py lpips "${RUN[@]}"
python eval/evaluate.py judge "${RUN[@]}" --judges eval/judges.json
python eval/evaluate.py score "${RUN[@]}"
```

### 查看运行结果

结果目录中的 `items/` 保存 SVG 和渲染图，`scores.csv` 记录逐题得分，`result.json` 汇总各项成绩。

```bash
python viewer/server.py
```

在浏览器中打开终端显示的地址。筛选方法和快捷键见[面板说明](viewer/README.md)。

## 引用

如果你的研究使用了 Unlimited SVG Bench，请引用我们的[技术报告](https://arxiv.org/abs/2612.24780)。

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
