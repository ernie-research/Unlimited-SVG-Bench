"""Install only the verified benchmark assets from an existing distribution, without networking."""
import argparse
import hashlib
import json
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(file):
    h = hashlib.sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def selected_files(source, manifest):
    files = dict(manifest["files"])
    files.update({k: v for k, v in manifest["optional_files"].items() if (source / k).is_file()})
    for name in files:
        path = source / name
        if Path(name).is_absolute() or ".." in Path(name).parts or path.resolve() != path:
            raise ValueError(f"不接受符号链接或越界路径 {name}")
        if not path.is_file():
            raise ValueError(f"缺少文件 {name}")
    return files


def prepare(source, dest, manifest):
    source, dest = source.resolve(), dest.absolute()
    files = selected_files(source, manifest)
    if dest.exists() or dest.is_symlink():
        raise ValueError(f"{dest} 已存在。请指定新的 --dest，或设置 USVG_DATA_DIR 直接使用已准备好的数据。")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent, prefix=".usvg-") as temp:
        payload = Path(temp) / "payload"
        for name, expected in files.items():
            dst = payload / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, dst)
            if sha256(dst) != expected:
                raise ValueError(f"SHA-256 校验失败 {name}")
        payload.rename(dest)
    print(f"已校验并导入 {len(files)} 个文件到 {dest}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="解压后的数据目录，含 items.json")
    parser.add_argument("--dest", type=Path, default=ROOT / "data", help="新目录，默认 data/")
    args = parser.parse_args()
    try:
        prepare(args.source.expanduser(), args.dest.expanduser(),
                json.loads((ROOT / "manifest.json").read_text(encoding="utf-8")))
    except (ValueError, OSError) as e:
        parser.error(str(e))
