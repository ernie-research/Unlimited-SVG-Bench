"""Fetch and verify the fonts and LPIPS resources for Unlimited SVG Bench."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import time
import urllib.request
import zipfile
from http.client import HTTPException
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FONTS = (
    ("archive.ubuntu.com/ubuntu/pool/main/f/fonts-dejavu/fonts-dejavu-core_2.37-8_all.deb",
     "40049660c194f3b8a2541fc7369efebb10e9f94bdac836a2f38fafedd10fa73a",
     "truetype/dejavu", ("DejaVuSans.ttf",)),
    ("archive.ubuntu.com/ubuntu/pool/main/f/fonts-noto-cjk/fonts-noto-cjk_20230817+repack1-3_all.deb",
     "7d64b985f6fe128c99eae5610d5c047338e572bdcfb2bb09736be01b824a7f6c",
     "opentype/noto", ("NotoSansCJK-Bold.ttc", "NotoSansCJK-Regular.ttc", "NotoSerifCJK-Regular.ttc")),
)
WHEEL = "weights/lpips/lpips-0.1.4-py3-none-any.whl"
CALIBRATION = "weights/lpips/alex.pth"
ALEXNET = "weights/lpips/checkpoints/alexnet-owt-7be5be79.pth"
WHEEL_URL = ("files.pythonhosted.org/packages/9b/13/1df50c7925d9d2746702719f40e864f51ed66f307b20ad32392f1ad2bb87/"
             "lpips-0.1.4-py3-none-any.whl")
ALEXNET_URL = "download.pytorch.org/models/alexnet-owt-7be5be79.pth"


def verify(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file: {path}")
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    if h.hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {path}")


def download(url, path, digest):
    for attempt in range(3):
        print(f"Downloading {path.name} (attempt {attempt + 1}/3)", flush=True)
        try:
            with urllib.request.urlopen("https://" + url, timeout=90) as src, path.open("wb") as out:
                shutil.copyfileobj(src, out, 1 << 20)
            verify(path, digest)
            return
        except (OSError, HTTPException, ValueError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def fetch(data):
    data = Path(os.path.abspath(data.expanduser()))
    hashes = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))["files"]
    names = [f"fonts/{f}" for _, _, _, files in FONTS for f in files] + [WHEEL, CALIBRATION, ALEXNET]
    missing = set()
    for name in names:
        dst = data / name
        if dst.resolve() != dst or dst.is_symlink():
            raise ValueError(f"Refusing linked path: {dst}")
        if dst.exists():
            verify(dst, hashes[name])
        else:
            missing.add(name)

    def install(source, name):
        verify(source, hashes[name])
        dst = data / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.resolve() != dst:
            raise ValueError(f"Refusing linked path: {dst}")
        os.link(source, dst)  # Publish verified files without overwriting any existing path.
        print(f"Installed {name}")

    if not missing:
        print("All seven resources are already verified.")
        return
    data.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=data, prefix=".resources-") as tmp:
        work = Path(tmp)
        for url, digest, directory, files in FONTS:
            needed = [f for f in files if f"fonts/{f}" in missing]
            if not needed:
                continue
            if not shutil.which("dpkg-deb"):
                raise ValueError("Install dpkg-deb to extract the font packages.")
            package = work / Path(url).name
            download(url, package, digest)
            folder = work / package.stem
            subprocess.run(["dpkg-deb", "-x", package, folder], check=True)
            for f in needed:
                install(folder / "usr/share/fonts" / directory / f, f"fonts/{f}")
        for name, url in ((WHEEL, WHEEL_URL), (ALEXNET, ALEXNET_URL)):
            if name in missing:
                file = work / Path(name).name
                download(url, file, hashes[name])
                install(file, name)
        if CALIBRATION in missing:
            file = work / "alex.pth"
            with zipfile.ZipFile(data / WHEEL) as wheel:
                file.write_bytes(wheel.read("lpips/weights/v0.1/alex.pth"))
            install(file, CALIBRATION)
    print("Verified all seven resources.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data", help="Benchmark data directory")
    try:
        fetch(parser.parse_args().data_dir)
    except (OSError, HTTPException, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as exc:
        parser.error(str(exc))
