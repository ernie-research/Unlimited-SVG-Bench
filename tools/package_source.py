"""Build a reproducible source ZIP from checked text and pinned README images."""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "UnlimitedSVGBench"
BINARY_SHA256 = {
    "docs/assets/paper-badge.svg": "0122d64ea540862c2a3059db38233eed65deb4aed2b0c13b40aa4c73bcf53a1f",
    "docs/assets/code-badge.svg": "6b4ffd082f66f3995a35b53d2cfac59cf9b87e82089930605c6a899033e45bac",
    "docs/assets/dataset-badge.svg": "32a0fa09b393a6b66711061d9a2a85de17631ba0f8c6a7740b30a709ddd8b589",
    "docs/assets/model-code-badge.svg": "8ac1ad905def8ae6f563102324c1808f0d350aefc1e657571ba4576923c12509",
    "docs/assets/model-badge.svg": "51e37a615887ec73664c17f84efa942283befd105e24edcd219ed7bc75f02c6e",
    "docs/assets/modelscope-badge.svg": "75e75b9730cd4683c75cdd1af2f605bb2e5cf42f784771a0cd206e4da2fdb846",
    "docs/assets/blog-badge.svg": "8ea330f65716cf3503069a277c21d6ef870f0565150e18fcafd7f11e9c417fe8",
    "docs/assets/twitter-badge.svg": "4678caa7c998e335f7f8277f3691fce69ebfb71a399e825c40de0d36f4d1b86b",
    "docs/assets/trendshift-badge.svg": "a6c281fe58e09490551405c6d4ad786e6284e70ef9869ef4f085143219a2c2f0",
    "docs/assets/logo.png": "e1c533934d3d5abaa1666c8ce858d4f2195b14471c7e3b8f3da772972359652d",
    "docs/assets/unlimited-logo.jpg": "a098c045427e35a37f2f334116f3cbfb62b9fdafec9675482c65422a2f2dc362",
    "docs/assets/vehicle-012-ref.jpg": "3afec668bd773f1235de6135a1380ec33de9ad6a3d5bdd2bac650c0dbcc6ed8a",
    "docs/assets/vehicle-012-ul.jpg": "b6df24815258fae41778b87be40cfc1e4a5cb4f54c6c8b8f6b5bce0b8308b685",
    "docs/assets/vehicle-012-gpt.jpg": "147d4c81c78a8e57f3fe1260349c0e7227f2227ce8ac6852212ddb4c2dd4291d",
    "docs/assets/vehicle-012-gemini.jpg": "c24e37ba8fd362e69cf9cf9c29e955848427f89764e2b0c79457da4c4b4be47e",
    "docs/assets/vehicle-012-claude.jpg": "5e99057592955f28ff1455bdea1ab9d6af4352336aea969a67926433baff5c9c",
    "docs/assets/vehicle-012-qwen.jpg": "c2ca17c6257bc2df82c99743bd2ea5df7666cca778e96302e66ae03ceb0e53bb",
    "docs/assets/vehicle-012-glm.jpg": "a11d70d3ee58811edb6fab9961cb0efa7dfebabbe3cddb4baaa529f5e9d71f12",
    "docs/assets/vehicle-012-kimi.jpg": "022317cdea868bb136fb94c3aac8137c11fe0242176a8b94dbda3cd233d3b598",
    "docs/assets/vehicle-012-ds.jpg": "462d2d74797fb9ec153bde4d761ef52e903cff45bcc93014feabd713605a4ab5",
    "docs/assets/art-075-ref.jpg": "bee86b9a237a60bc147fe15497394051c71e7d4612bd996c5b456eab3db2d5f9",
    "docs/assets/art-075-ul.jpg": "e27cf650b9a361326e57df34c3f584dd8660f0c0e1672b728c04dab9b77906b2",
    "docs/assets/art-075-gpt.jpg": "327a822887d1eef94e3264d79bc7e8050b4a01c4f6d546faef1ca641f8113969",
    "docs/assets/art-075-gemini.jpg": "45a52606e9a46d576baa2db4f96bedcf91086f6e9c7860549807f52cd8bde0df",
    "docs/assets/art-075-claude.jpg": "4711746c41468c263205b3faba7821ac5b16a7bea993a9903866089b18d701da",
    "docs/assets/art-075-qwen.jpg": "e71b2af1aac63e3f892dfa122c0517ebbc400788f4adb0c3d290ab473cd0c3c8",
    "docs/assets/art-075-glm.jpg": "8e321b74b907afbc7e27ad3e95fe14d65e9d25ab042e16c4992bf0eef85409e2",
    "docs/assets/art-075-kimi.jpg": "70b7c93ab815afb458a0b62ded556a2d7207c6aac7cd9259352c4cf098416561",
    "docs/assets/art-075-ds.jpg": "91e7ed2a340b7eb5e0c33fb46a7912b292bc0aa5e40b2248aa95e84c1136495a",
    "docs/assets/nature-027-ref.jpg": "076520dc576db26015c542f60a315cbd5c9b995f96d3493703be7b8defc50fc5",
    "docs/assets/nature-027-ul.jpg": "b21b57c84c21b110e22dbf52779622dc5cc4f8d4b9c3723da089c21861603213",
    "docs/assets/nature-027-gpt.jpg": "5e96c2632f34c1b048dfb39fab361e683d1d4348903350b1e08acad2f56b9252",
    "docs/assets/nature-027-gemini.jpg": "e577a1b02a87ad0e4e7fef3f48907116c666c857d978dfa79ca03038cf1fbef7",
    "docs/assets/nature-027-claude.jpg": "391aa908d5e1e3496258e047cf092f896f55f166f4877dfae6d93b155f3e1bfa",
    "docs/assets/nature-027-qwen.jpg": "0b9198ea62740635979645df76f3f18c8548719ff6288c8e089cb67fbcb455f9",
    "docs/assets/nature-027-glm.jpg": "ec5f2713b9e8bede89c6300cbde8ab85c9b790b3a508d945d8b840c00b94b0ab",
    "docs/assets/nature-027-kimi.jpg": "88d80a7a1b7617341883ddfb758bc3d6813db7d353357ed70c214b0ca6ba14d5",
    "docs/assets/nature-027-ds.jpg": "3a7b6252d6d4734a3b947a2e6857b5022d3a8f4d0e92e5ab5a6349c5581229b6",
    "docs/assets/wordart-070-ref.jpg": "e53d650db7c8ba7e762ba30082cdb63f2f336e13f2172760f5ac26aee101ed51",
    "docs/assets/wordart-070-ul.jpg": "7b35d597210d32d1d4c4fdfcb0f6722463430c00a2a3484c895fb5d84cdb9ccd",
    "docs/assets/wordart-070-gpt.jpg": "102252b5690f4f6f3a21c96a502e26549c3259587d45c899ff6dc721527d7ded",
    "docs/assets/wordart-070-gemini.jpg": "3f43ccd527b4512334bddbcc43f8df3a487b3605175c8b610bbd015bf64b9425",
    "docs/assets/wordart-070-claude.jpg": "500e55788a230c809507b65d47fc3642859faebc129894262d437227267bf5d0",
    "docs/assets/wordart-070-qwen.jpg": "375f02fc8829a984d2418ba7755fa97d87d335f7526736347ce9a3c075cd41cc",
    "docs/assets/wordart-070-glm.jpg": "70699d17535d934dea9200645b0763a9ff6f00b4ca6395d223a1a8ed1759dd13",
    "docs/assets/wordart-070-kimi.jpg": "8deaa1820c44e23b303db6c74b1d786bbf666ecc5f16ff3ed0e55707d296c23b",
    "docs/assets/wordart-070-ds.jpg": "3cb16f377367ea809aad8b8999b7f96693ab4f37bd6ad6b7d027334fdb03e140",
    "docs/assets/design-015-ref.jpg": "c5cadcfbf09d9225a2569b4723206172fecaf2c43e48fe953c6c8a23a686d531",
    "docs/assets/design-015-ul.jpg": "e97979fcd15379efed8fefc0a19d7098f8f3b8277e20168d623e51d4fcf72232",
    "docs/assets/design-015-gpt.jpg": "cce99bcc003015ba6453417d77cd95811d97018745add9e6921b4d1608baf713",
    "docs/assets/design-015-gemini.jpg": "d90b37d0ace1e7f0b7eb73e30b093e1d28ed0d7518117d3c21b54e8ad7c4605a",
    "docs/assets/design-015-claude.jpg": "9624c879cab204124ef8e26d83247fb8eaa014c54a6d53e99a449d3f3876b3f1",
    "docs/assets/design-015-qwen.jpg": "2e78c99d73c7ad1cf300f79fa91630836b026a75d08f34191cd65d5b9f07317b",
    "docs/assets/design-015-glm.jpg": "ce5eaf1c9ba6d2054e4a9d3d95493f9524656dd56a5bd80b043e5901577f68d1",
    "docs/assets/design-015-kimi.jpg": "5bac838719ac48557c30057b2274f02ec3f8506cba6f9f1520b2be034473d566",
    "docs/assets/design-015-ds.jpg": "d2d73b04f4de1de0fca14bbe26e560e4f88f80b1cb1f809d181c3d840c90d839",
    "docs/assets/vehicle-012-comparison.svg": "fba122e671f5394c622a0b2ee72321034174663ce32ae2e656d73d5760d58db4",
    "docs/assets/art-075-comparison.svg": "f026f4750848332e6f3305f98350afb541f741bde86f84bd4940e00d7c163699",
    "docs/assets/nature-027-comparison.svg": "8780564276dfe339080176d28c61fc4e1f52fc1a86b67766276ada052a018cf8",
    "docs/assets/wordart-070-comparison.svg": "c2b64b50aacc4c38cdb026fa7755106f8b23e70f090762dbb0931002a5e21dda",
    "docs/assets/design-015-comparison.svg": "f57aceaa38de1b03bab994ee9da6a17e295c7401386501157dea1e9906931243",
}
FILES = (
    ".gitattributes", ".gitignore", "README.md", "README.zh-CN.md", "SCORING.md", "manifest.json",
    "requirements.txt", "requirements-demo.txt",
    "docs/EXPERIMENTS.md", "docs/ASSETS.md", "docs/assets/LICENSE", *BINARY_SHA256,
    "docs/assets/overview.svg", "docs/assets/overview-zh.svg",
    "eval/__init__.py", "eval/evaluate.py", "eval/judges.example.json",
    "examples/compare.html", "examples/demo.py", "examples/harbor.svg", "examples/orbit.svg",
    "prompts/work_prompt.txt", "prompts/judge_prompt.txt",
    "tests/test_pipeline.py", "tests/test_distribution.py",
    "tools/prepare_data.py", "tools/fetch_resources.py", "tools/package_source.py",
    "viewer/README.md", "viewer/server.py", "viewer/app.js", "viewer/style.css", "viewer/index.html",
)
PRIVATE = re.compile(
    r"(?i)(?:/[r]oot/|/[h]ome/[^/]+/|/[U]sers/[^/]+/|step[_-]?\d+"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|\bsk-[a-z0-9_-]{16,}"
    r"|\bbearer\s+[a-z0-9._~+/-]{8,}|\b(?:api[_-]?key|access[_-]?token|password|secret)"
    r"""['"]?\s*[:=]\s*['"][^'"\s]{6,}['"]"""
    r"|[\w.+-]+@[\w.-]+\.[a-z]{2,})"
)
LINK = re.compile(r"(?i)\bhttps?://([\w.@-]+)")
URL_TOKEN = re.compile(r"""[^\s<>"'\x60)}]+""")
SOURCE_HOSTS = {"127.0.0.1", "www.w3.org", "judge.invalid", "model.invalid", "your-gateway.example"}
SHOWCASE_FILES = {"README.md", "README.zh-CN.md", "docs/ASSETS.md", "examples/compare.html"}
README_URLS = {"https://" + path for path in (
    "arxiv.org/pdf/2612.24780",
    "arxiv.org/abs/2612.24780",
    "github.com/baidu/Unlimited-SVG#release",
    "github.com/modelscope",
    "huggingface.co/baidu/Unlimited-SVG",
    "huggingface.co/spaces/akhaliq/Unlimited-SVG-ZeroGPU",
    "modelscope.cn/models/baidu/Unlimited-SVG",
    "trendshift.io/repositories/390540",
    "unlimited-svg.github.io/",
    "x.com/Baidu_Inc",
    "x.com/_akhaliq",
    "github.com/ernie-research/Unlimited-SVG-Bench",
    "huggingface.co/datasets/ernie-research/Unlimited-SVG-Bench",
)}
SHOWCASE_URLS = {"https://" + path for path in (
    "github.com/baidu/Unlimited-SVG",
    "unlimited-svg.github.io/#case-gallery",
)}


def validate_text(name, content):
    text = content.decode("utf-8")
    if PRIVATE.search(text):
        raise ValueError(f"Review possible private content in {name}")
    for link in LINK.finditer(text):
        if link.group(1).lower() in SOURCE_HOSTS:
            continue
        url = URL_TOKEN.match(text, link.start()).group()
        if name in ("README.md", "README.zh-CN.md") and url in README_URLS:
            continue
        if name not in SHOWCASE_FILES or url not in SHOWCASE_URLS:
            raise ValueError(f"Review unexpected URL in {name}")


def collect():
    files = {}
    for name in sorted(FILES):
        path = ROOT / name
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"Missing or linked path: {name}")
        content = path.read_bytes()
        if name in BINARY_SHA256:
            if hashlib.sha256(content).hexdigest() != BINARY_SHA256[name]:
                raise ValueError(f"Changed README image: {name}")
        if name not in BINARY_SHA256 or name.endswith(".svg"):
            validate_text(name, content)
        files[name] = content
    cfg = json.loads(files["eval/judges.example.json"])
    manifest = json.loads(files["manifest.json"])
    example = {f"judge-{n}": {"base_url": "https://YOUR-GATEWAY.example/v1",
                              "api_key_env": "JUDGE_API_KEY", "model": f"YOUR-JUDGE-{n}",
                              "concurrency": 2} for n in range(1, 6)}
    if cfg != example or manifest["protocol"]["seats"] != list(example):
        raise ValueError("Expected a placeholder-only judge configuration")
    for name, digest in manifest["prompts"].items():
        if hashlib.sha256(files[name]).hexdigest() != digest:
            raise ValueError(f"Changed prompt: {name}")
    return files


def build(out):
    files = collect()
    out.mkdir(parents=True, exist_ok=True)
    archive = out / f"{NAME}-source.zip"
    if archive.is_symlink() or archive.with_suffix(".zip.sha256").is_symlink():
        raise ValueError("Refusing to write to a symlink")
    with zipfile.ZipFile(archive, "w") as z:
        for name, content in files.items():
            item = zipfile.ZipInfo(f"{NAME}/{name}", date_time=(2026, 12, 10, 0, 0, 0))
            item.create_system = 3
            item.external_attr = 0o100644 << 16
            z.writestr(item, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    print(build(parser.parse_args().out))
