#!/usr/bin/env python3
"""Download and verify upstream skywind3000/ECDICT CSV and patch files."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import ssl
import subprocess
import sys
import urllib.error
import urllib.request


UPSTREAM_REPO = "skywind3000/ECDICT"
DEFAULT_REF = "master"
USER_AGENT = "ecdict-macos-dictionary/1.3.0"

DATASETS: dict[str, tuple[tuple[str, str], ...]] = {
    "mini": (
        ("ecdict.mini.csv", "ecdict.mini.csv"),
    ),
    "ecdict": (
        ("ecdict.csv", "ecdict.csv"),
    ),
    "patches": (
        ("contributions/translation-updates-20261020/changes.csv", "changes.csv"),
        ("contributions/translation-updates-20261020/news.csv", "news.csv"),
    ),
    "stardict": (
        ("stardict.7z", "stardict.7z"),
    ),
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def raw_url(repo: str, ref: str, remote_path: str) -> str:
    return f"https://raw.githubusercontent.com/{repo}/{ref}/{remote_path}"


def _build_ssl_context() -> ssl.SSLContext:
    """Build a verified SSL context, using certifi when available."""
    try:
        import certifi  # type: ignore[import-not-found]
    except ImportError:
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=certifi.where())


def _download_with_curl(curl_bin: str, url: str, tmp_path: Path) -> None:
    cmd = [
        curl_bin,
        "-fL",
        "--retry",
        "3",
        "--retry-delay",
        "2",
        "-A",
        USER_AGENT,
        "-o",
        str(tmp_path),
    ]
    if sys.stderr.isatty():
        cmd.append("--progress-bar")
    else:
        cmd.append("-sS")
    cmd.append(url)
    subprocess.run(cmd, check=True)


def _download_with_urllib(url: str, tmp_path: Path) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(
            request,
            timeout=120,
            context=_build_ssl_context(),
        ) as response, tmp_path.open("wb") as out:
            shutil.copyfileobj(response, out)
    except urllib.error.URLError as exc:
        if isinstance(exc.reason, ssl.SSLCertVerificationError):
            raise RuntimeError(
                "Python SSL 证书校验失败。在 macOS 上请先运行 "
                "`/Applications/Python 3.x/Install Certificates.command`，"
                "或安装/确保系统 `curl` 可用后重试。"
            ) from exc
        raise


def download_file(url: str, destination: Path) -> dict[str, object]:
    destination.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = destination.with_suffix(destination.suffix + ".part")
    try:
        curl_bin = shutil.which("curl")
        if curl_bin:
            _download_with_curl(curl_bin, url, tmp_path)
        else:
            _download_with_urllib(url, tmp_path)
        tmp_path.replace(destination)
    except BaseException:
        if tmp_path.exists():
            tmp_path.unlink()
        raise
    return {
        "file": destination.name,
        "path": str(destination),
        "url": url,
        "bytes": destination.stat().st_size,
        "sha256": sha256_file(destination),
    }


def extract_stardict_7z(archive: Path, output_dir: Path) -> Path | None:
    """Extract stardict.7z using the first working 7z-capable extractor on the host."""
    candidates: list[list[str]] = []
    for name in ("7z", "7zz", "7za"):
        if binary := shutil.which(name):
            candidates.append([binary, "x", "-y", f"-o{output_dir}", str(archive)])
    if unar := shutil.which("unar"):
        candidates.append([unar, "-f", "-o", str(output_dir), str(archive)])
    if bsdtar := shutil.which("bsdtar"):
        candidates.append([bsdtar, "-xf", str(archive), "-C", str(output_dir)])

    csv_path = output_dir / "stardict.csv"
    for cmd in candidates:
        try:
            subprocess.run(cmd, check=True)
        except subprocess.CalledProcessError:
            continue
        if csv_path.exists():
            return csv_path
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        choices=("mini", "ecdict", "stardict", "patches"),
        default="ecdict",
        help="要下载的上游数据集（mini=样例, ecdict=76万基础CSV, stardict=340万7z, patches=2026-10补丁）",
    )
    parser.add_argument(
        "--include-patches",
        action="store_true",
        help="同时下载 2026-10 社区中文释义补丁（changes.csv 与 news.csv）",
    )
    parser.add_argument(
        "--extract",
        action="store_true",
        help="下载 stardict.7z 后尝试自动解压（需要系统安装 7z/7zz/unar 或支持 7z 的 bsdtar）",
    )
    parser.add_argument(
        "--ref",
        default=DEFAULT_REF,
        help=f"上游 GitHub 分支或提交哈希（默认：{DEFAULT_REF}）",
    )
    parser.add_argument(
        "--repo",
        default=UPSTREAM_REPO,
        help=f"上游仓库（默认：{UPSTREAM_REPO}）",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/ecdict"),
        help="输出目录（默认：data/ecdict，已被 .gitignore 忽略）",
    )
    args = parser.parse_args()

    targets = list(DATASETS[args.dataset])
    if args.include_patches and args.dataset != "patches":
        targets.extend(DATASETS["patches"])

    manifest: list[dict[str, object]] = []
    for remote_path, local_name in targets:
        url = raw_url(args.repo, args.ref, remote_path)
        print(f"Downloading {remote_path} -> {args.output / local_name}", file=sys.stderr)
        manifest.append(download_file(url, args.output / local_name))

    extracted_ok = True
    if args.dataset == "stardict" and args.extract:
        archive = args.output / "stardict.7z"
        extracted = extract_stardict_7z(archive, args.output)
        if extracted is None:
            extracted_ok = False
            print(
                "下载已完成，但未能自动解压 stardict.7z（未找到可用的 7z/7zz/unar，或当前 bsdtar 不支持 7z）。\n"
                "请在 macOS 上安装 p7zip 后手动解压：\n"
                f"  brew install p7zip\n"
                f"  7z x -o{args.output} {archive}",
                file=sys.stderr,
            )
        else:
            manifest.append(
                {
                    "file": extracted.name,
                    "path": str(extracted),
                    "bytes": extracted.stat().st_size,
                    "sha256": sha256_file(extracted),
                }
            )

    summary = {"repo": args.repo, "ref": args.ref, "files": manifest}
    manifest_path = args.output / "manifest.json"
    manifest_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not extracted_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
