#!/bin/bash

set -euo pipefail
export COPYFILE_DISABLE=1

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPOSITORY_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
DICTIONARY_NAME="ECDICT 简明英汉字典.dictionary"
INFO_PLIST="$REPOSITORY_ROOT/dictionary-source/MyInfo.plist"
XML_OUTPUT="$REPOSITORY_ROOT/dictionary-source/ECDICT-styled.xml"

SOURCE_PATH=""
SOURCE_FORMAT=""
PATCH_CHANGES=""
PATCH_NEWS=""
ECDICT_VERSION=""
OUTPUT_DIR="$REPOSITORY_ROOT/dist"
SKIP_DDK=0

usage() {
    cat <<'EOF'
用法：scripts/build_release.sh (--source-csv PATH | --source-mdx PATH) [选项]

一键执行：导出 XML → 校验 XML 良构性 → Apple DDK 编译 .dictionary → 打包 ZIP/PKG → 生成 SHA256SUMS.txt。

数据源（二选一，必填）：
  --source-csv PATH      使用 ECDICT CSV（如 stardict.csv 或 ecdict.csv）
  --source-mdx PATH      使用历史 ECDICT MDX（如 简明英汉字典增强版.mdx）

可选参数：
  --patch-changes PATH   叠加 2026-10 changes.csv 释义补丁（仅 CSV 模式）
  --patch-news PATH      追加 2026-10 news.csv 新增词条（仅 CSV 模式）
  --ecdict-version TEXT  写入前言与附录页的数据源版本说明
  --output-dir DIR       发布产物输出目录（默认：dist/）
  --skip-ddk             仅执行 XML 导出与流式校验，跳过 Apple DDK 编译与打包
  -h, --help             显示本帮助信息
EOF
}

fail() {
    printf '构建失败：%s\n' "$1" >&2
    exit 1
}

read_plist_version() {
    local plist_path="$1"
    [[ -f "$plist_path" ]] || fail "找不到 Info.plist：$plist_path"
    if [[ -x /usr/libexec/PlistBuddy ]]; then
        /usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$plist_path"
    elif command -v python3 >/dev/null 2>&1; then
        python3 -c 'import plistlib, sys; print(plistlib.load(open(sys.argv[1], "rb"))["CFBundleShortVersionString"])' "$plist_path"
    else
        fail "无法从 $plist_path 读取版本号（缺少 PlistBuddy 和 python3）。"
    fi
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --source-csv)
            [[ $# -ge 2 ]] || fail "--source-csv 需要文件路径。"
            SOURCE_PATH="$2"
            SOURCE_FORMAT="csv"
            shift 2
            ;;
        --source-mdx)
            [[ $# -ge 2 ]] || fail "--source-mdx 需要文件路径。"
            SOURCE_PATH="$2"
            SOURCE_FORMAT="mdx"
            shift 2
            ;;
        --patch-changes)
            [[ $# -ge 2 ]] || fail "--patch-changes 需要文件路径。"
            PATCH_CHANGES="$2"
            shift 2
            ;;
        --patch-news)
            [[ $# -ge 2 ]] || fail "--patch-news 需要文件路径。"
            PATCH_NEWS="$2"
            shift 2
            ;;
        --ecdict-version)
            [[ $# -ge 2 ]] || fail "--ecdict-version 需要版本描述。"
            ECDICT_VERSION="$2"
            shift 2
            ;;
        --output-dir)
            [[ $# -ge 2 ]] || fail "--output-dir 需要目录路径。"
            OUTPUT_DIR="$2"
            shift 2
            ;;
        --skip-ddk)
            SKIP_DDK=1
            shift
            ;;
        -h|--help)
            usage
            exit 0
            ;;
        *)
            fail "未知参数：$1（使用 --help 查看用法）。"
            ;;
    esac
done

[[ -n "$SOURCE_PATH" && -n "$SOURCE_FORMAT" ]] || fail "必须指定 --source-csv 或 --source-mdx。"
[[ -f "$SOURCE_PATH" ]] || fail "找不到源文件：$SOURCE_PATH"
if [[ -n "$PATCH_CHANGES" ]]; then
    [[ "$SOURCE_FORMAT" == "csv" ]] || fail "--patch-changes 仅支持 --source-csv。"
    [[ -f "$PATCH_CHANGES" ]] || fail "找不到补丁文件：$PATCH_CHANGES"
fi
if [[ -n "$PATCH_NEWS" ]]; then
    [[ "$SOURCE_FORMAT" == "csv" ]] || fail "--patch-news 仅支持 --source-csv。"
    [[ -f "$PATCH_NEWS" ]] || fail "找不到新增词条文件：$PATCH_NEWS"
fi

command -v python3 >/dev/null 2>&1 || fail "系统中找不到 python3。"

VERSION="${VERSION:-$(read_plist_version "$INFO_PLIST")}"
[[ -n "$VERSION" ]] || fail "无法确定发布版本号。"

printf '[1/4] 导出 Apple Dictionary XML（v%s，格式：%s）…\n' "$VERSION" "$SOURCE_FORMAT"
export_args=(
    "$REPOSITORY_ROOT/scripts/export_ecdict_styled.py"
    "$SOURCE_PATH"
    "$XML_OUTPUT"
    --format "$SOURCE_FORMAT"
)
if [[ -n "$PATCH_CHANGES" ]]; then
    export_args+=(--patch-changes "$PATCH_CHANGES")
fi
if [[ -n "$PATCH_NEWS" ]]; then
    export_args+=(--patch-news "$PATCH_NEWS")
fi
if [[ -n "$ECDICT_VERSION" ]]; then
    export_args+=(--ecdict-version "$ECDICT_VERSION")
fi
python3 "${export_args[@]}"

printf '[2/4] 流式校验导出的 XML 结构…\n'
python3 -c '
import sys
import xml.etree.ElementTree as ET

xml_path = sys.argv[1]
entry_tag = "{http://www.apple.com/DTDs/DictionaryService-1.0.rng}entry"
entries = 0
has_front_matter = False
for _, elem in ET.iterparse(xml_path, events=("end",)):
    if elem.tag == entry_tag:
        entries += 1
        if elem.get("id") == "front_back_matter":
            has_front_matter = True
        elem.clear()
assert entries > 0, "XML 中没有任何词条"
assert has_front_matter, "XML 中缺少 front_back_matter"
print(f"XML 校验通过：共 {entries} 条 d:entry（含 front_back_matter）")
' "$XML_OUTPUT"

if [[ "$SKIP_DDK" -eq 1 ]]; then
    printf '已按 --skip-ddk 跳过 Apple DDK 编译与打包。输出 XML：%s\n' "$XML_OUTPUT"
    exit 0
fi

[[ "$(uname -s)" == "Darwin" ]] || fail "编译 .dictionary 与打包 ZIP/PKG 仅支持 macOS（在 Linux 上可加 --skip-ddk 仅验证导出）。"

printf '[3/4] 使用 Apple Dictionary Development Kit 编译词典包…\n'
make -C "$REPOSITORY_ROOT/dictionary-source" all

bundle_path="$REPOSITORY_ROOT/dictionary-source/objects/$DICTIONARY_NAME"
[[ -d "$bundle_path/Contents" ]] || fail "编译后未找到词典包：$bundle_path"

printf '[4/4] 打包 ZIP、PKG 并生成 SHA256SUMS.txt…\n'
/bin/mkdir -p "$OUTPUT_DIR"
zip_name="ECDICT-macOS-Dictionary-v$VERSION.zip"
pkg_name="ECDICT-macOS-Dictionary-v$VERSION.pkg"
zip_path="$OUTPUT_DIR/$zip_name"
pkg_path="$OUTPUT_DIR/$pkg_name"

/bin/rm -f -- "$zip_path" "$pkg_path"
/usr/bin/ditto -c -k --norsrc --keepParent "$bundle_path" "$zip_path"
VERSION="$VERSION" "$REPOSITORY_ROOT/scripts/build_pkg.sh" "$bundle_path" "$pkg_path"
/bin/cp "$REPOSITORY_ROOT/scripts/install.sh" "$OUTPUT_DIR/install.sh"
/bin/chmod +x "$OUTPUT_DIR/install.sh"

(
    cd "$OUTPUT_DIR"
    /usr/bin/shasum -a 256 "$zip_name" "$pkg_name" "install.sh" > SHA256SUMS.txt
)

printf '\n构建完成，发布产物位于：%s\n' "$OUTPUT_DIR"
/bin/ls -lh "$zip_path" "$pkg_path" "$OUTPUT_DIR/install.sh" "$OUTPUT_DIR/SHA256SUMS.txt"
