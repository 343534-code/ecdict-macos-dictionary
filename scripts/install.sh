#!/bin/bash

set -euo pipefail

REPOSITORY="343534-code/ecdict-macos-dictionary"
DICTIONARY_NAME="ECDICT 简明英汉字典.dictionary"
INSTALL_DIR="${ECDICT_INSTALL_DIR:-$HOME/Library/Dictionaries}"
SYSTEM_DICTIONARY="${ECDICT_SYSTEM_DICTIONARY:-/Library/Dictionaries/$DICTIONARY_NAME}"
LATEST_API_URL="${ECDICT_RELEASE_API_URL:-https://api.github.com/repos/$REPOSITORY/releases/latest}"
MIN_FREE_KB=1572864 # 1.5 GiB

ACTION="install"
TARGET_VERSION="latest"
OPEN_MODE="ask" # ask | always | never
LANG_MODE="${ECDICT_LANG:-auto}"
work_dir=""

detect_lang() {
    if [[ "$LANG_MODE" == "zh" || "$LANG_MODE" == "en" ]]; then
        printf '%s' "$LANG_MODE"
        return
    fi
    local locale="${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}"
    case "$locale" in
        en*|EN*)
            printf 'en'
            ;;
        *)
            printf 'zh'
            ;;
    esac
}

msg() {
    local zh="$1"
    local en="$2"
    shift 2
    if [[ "$UI_LANG" == "en" ]]; then
        # shellcheck disable=SC2059
        printf "$en" "$@"
    else
        # shellcheck disable=SC2059
        printf "$zh" "$@"
    fi
}

fail() {
    local zh="$1"
    local en="$2"
    shift 2
    if [[ "$UI_LANG" == "en" ]]; then
        # shellcheck disable=SC2059
        printf "Installation failed: $en\n" "$@" >&2
    else
        # shellcheck disable=SC2059
        printf "操作失败：$zh\n" "$@" >&2
    fi
    exit 1
}

cleanup() {
    if [[ -n "$work_dir" && -d "$work_dir" ]]; then
        /bin/rm -rf -- "$work_dir"
    fi
}

normalize_version_tag() {
    local raw="$1"
    if [[ "$raw" == "latest" ]]; then
        printf 'latest'
        return 0
    fi
    if [[ ! "$raw" =~ ^[A-Za-z0-9._-]+$ ]]; then
        return 1
    fi
    if [[ "$raw" =~ ^[0-9] ]]; then
        printf 'v%s' "$raw"
    else
        printf '%s' "$raw"
    fi
}

strip_leading_v() {
    local ver="$1"
    ver="${ver#v}"
    ver="${ver#V}"
    printf '%s' "$ver"
}

# Compare two semantic versions (ignoring leading 'v').
# Prints -1 (a < b), 0 (a == b), 1 (a > b), or "unknown" if non-numeric.
compare_versions() {
    local a
    local b
    a="$(strip_leading_v "$1")"
    b="$(strip_leading_v "$2")"
    /usr/bin/awk -v a="$a" -v b="$b" '
        BEGIN {
            if (a !~ /^[0-9]+(\.[0-9]+)*(-[A-Za-z0-9._-]+)?$/ || b !~ /^[0-9]+(\.[0-9]+)*(-[A-Za-z0-9._-]+)?$/) {
                print "unknown"
                exit 0
            }
            a_pre = ""
            b_pre = ""
            if (index(a, "-") > 0) {
                a_pre = substr(a, index(a, "-") + 1)
                a = substr(a, 1, index(a, "-") - 1)
            }
            if (index(b, "-") > 0) {
                b_pre = substr(b, index(b, "-") + 1)
                b = substr(b, 1, index(b, "-") - 1)
            }
            na = split(a, pa, ".")
            nb = split(b, pb, ".")
            n = (na > nb ? na : nb)
            for (i = 1; i <= n; i++) {
                va = (i <= na ? pa[i] + 0 : 0)
                vb = (i <= nb ? pb[i] + 0 : 0)
                if (va < vb) { print "-1"; exit 0 }
                if (va > vb) { print "1"; exit 0 }
            }
            if (a_pre == "" && b_pre != "") { print "1"; exit 0 }
            if (a_pre != "" && b_pre == "") { print "-1"; exit 0 }
            if (a_pre < b_pre) { print "-1"; exit 0 }
            if (a_pre > b_pre) { print "1"; exit 0 }
            print "0"
        }
    '
}

extract_json_tag_name() {
    local json_file="$1"
    /usr/bin/grep -oE '"tag_name"[[:space:]]*:[[:space:]]*"[^"]+"' "$json_file" 2>/dev/null \
        | /usr/bin/head -n 1 \
        | /usr/bin/sed -E 's/.*"tag_name"[[:space:]]*:[[:space:]]*"([^"]+)"/\1/' || true
}

extract_json_asset_url() {
    local json_file="$1"
    local pattern="$2"
    /usr/bin/grep -oE "\"browser_download_url\"[[:space:]]*:[[:space:]]*\"[^\"]*${pattern}\"" "$json_file" 2>/dev/null \
        | /usr/bin/head -n 1 \
        | /usr/bin/sed -E 's/.*"([^"]+)"$/\1/' || true
}

show_help() {
    if [[ "$UI_LANG" == "en" ]]; then
        cat <<'EOF'
Usage: install.sh [OPTIONS]

Install, inspect, or uninstall ECDICT macOS Dictionary for the current user.

Options:
  --status             Show installed dictionary locations, versions, and update status
  --version <tag>      Install a specific GitHub Release tag (e.g. v2.0.0; default: latest)
  --open               Open Dictionary.app automatically after installation
  --no-open            Do not prompt or open Dictionary.app after installation
  --uninstall          Remove the user-level dictionary from ~/Library/Dictionaries
  --lang zh|en         Override output language (default: auto-detected from locale)
  -h, --help           Show this help message

Environment variables:
  ECDICT_INSTALL_DIR          Override install directory (default: ~/Library/Dictionaries)
  ECDICT_LANG                 Override output language (zh or en)
  ECDICT_RELEASE_API_URL      Override GitHub Release API endpoint (testing / mirrors)
  ECDICT_SKIP_RESTART=1       Skip restarting Dictionary and Lookup services
  ECDICT_SKIP_SPACE_CHECK=1   Skip the 1.5 GiB free disk space preflight check
  ECDICT_SKIP_UPDATE_CHECK=1  Skip remote GitHub Release lookup during --status
EOF
    else
        cat <<'EOF'
用法：install.sh [选项]

为当前 macOS 用户安装、检查更新或卸载 ECDICT 简明英汉字典。

选项：
  --status             检查本机词典安装路径与版本，并对比远端最新正式版
  --version <tag>      安装指定 GitHub Release 版本（如 v2.0.0，默认：latest）
  --open               安装完成后自动打开“词典”App
  --no-open            安装完成后不询问也不自动打开“词典”App
  --uninstall          卸载 ~/Library/Dictionaries 中的用户级词典
  --lang zh|en         指定提示语言（默认根据系统语言自动切换）
  -h, --help           显示本帮助信息

环境变量：
  ECDICT_INSTALL_DIR          自定义安装目录（默认：~/Library/Dictionaries）
  ECDICT_LANG                 指定输出语言（zh 或 en）
  ECDICT_RELEASE_API_URL      自定义 GitHub Release API 地址（用于测试或镜像）
  ECDICT_SKIP_RESTART=1       跳过重启“词典”与系统查询服务
  ECDICT_SKIP_SPACE_CHECK=1   跳过 1.5 GiB 剩余磁盘空间预检
  ECDICT_SKIP_UPDATE_CHECK=1  执行 --status 时跳过远端版本检查
EOF
    fi
}

while [[ $# -gt 0 ]]; do
    case "$1" in
        --status)
            ACTION="status"
            shift
            ;;
        --uninstall)
            ACTION="uninstall"
            shift
            ;;
        --version)
            if [[ $# -lt 2 ]]; then
                UI_LANG="$(detect_lang)"
                fail "--version 需要版本标签参数（如 v2.0.0 或 latest）。" "--version requires a tag argument (e.g. v2.0.0 or latest)."
            fi
            if ! TARGET_VERSION="$(normalize_version_tag "$2")"; then
                UI_LANG="$(detect_lang)"
                fail "无效的版本标签：%s（仅允许字母、数字及 . _ -）。" "Invalid version tag: %s (only letters, digits, and . _ - are allowed)." "$2"
            fi
            shift 2
            ;;
        --version=*)
            ver_val="${1#--version=}"
            if [[ -z "$ver_val" ]] || ! TARGET_VERSION="$(normalize_version_tag "$ver_val")"; then
                UI_LANG="$(detect_lang)"
                fail "无效的版本标签：%s（仅允许字母、数字及 . _ -）。" "Invalid version tag: %s (only letters, digits, and . _ - are allowed)." "$ver_val"
            fi
            shift
            ;;
        --open)
            OPEN_MODE="always"
            shift
            ;;
        --no-open)
            OPEN_MODE="never"
            shift
            ;;
        --lang)
            if [[ $# -lt 2 ]]; then
                UI_LANG="$(detect_lang)"
                fail "--lang 需要参数 zh 或 en。" "--lang requires 'zh' or 'en'."
            fi
            case "$2" in
                zh|en)
                    LANG_MODE="$2"
                    ;;
                *)
                    UI_LANG="$(detect_lang)"
                    fail "不支持的语言参数：%s（请使用 zh 或 en）。" "Unsupported language: %s (use zh or en)." "$2"
                    ;;
            esac
            shift 2
            ;;
        --lang=*)
            lang_val="${1#--lang=}"
            case "$lang_val" in
                zh|en)
                    LANG_MODE="$lang_val"
                    ;;
                *)
                    UI_LANG="$(detect_lang)"
                    fail "不支持的语言参数：%s（请使用 zh 或 en）。" "Unsupported language: %s (use zh or en)." "$lang_val"
                    ;;
            esac
            shift
            ;;
        -h|--help)
            ACTION="help"
            shift
            ;;
        *)
            UI_LANG="$(detect_lang)"
            fail "未知参数：%s（使用 --help 查看用法）。" "Unknown argument: %s (run with --help for usage)." "$1"
            ;;
    esac
done

UI_LANG="$(detect_lang)"

if [[ "$ACTION" == "help" ]]; then
    show_help
    exit 0
fi

[[ "$(uname -s)" == "Darwin" ]] || fail "此安装脚本仅支持 macOS。" "This installer is only supported on macOS."
[[ -n "$INSTALL_DIR" && "$INSTALL_DIR" != "/" ]] || fail "安装目录不安全。" "Unsafe install directory."

read_bundle_version() {
    local plist_path="$1/Contents/Info.plist"
    if [[ ! -f "$plist_path" ]]; then
        printf 'unknown'
        return
    fi
    if [[ -x /usr/libexec/PlistBuddy ]]; then
        /usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$plist_path" 2>/dev/null || printf 'unknown'
    elif command -v python3 >/dev/null 2>&1; then
        python3 -c 'import plistlib, sys; print(plistlib.load(open(sys.argv[1], "rb")).get("CFBundleShortVersionString", "unknown"))' "$plist_path" 2>/dev/null || printf 'unknown'
    else
        printf 'unknown'
    fi
}

restart_dictionary_services() {
    if [[ "${ECDICT_SKIP_RESTART:-0}" != "1" ]]; then
        /usr/bin/killall -9 LookupViewService >/dev/null 2>&1 || true
        /usr/bin/killall -9 com.apple.DictionaryServiceHelper >/dev/null 2>&1 || true
        /usr/bin/killall Dictionary >/dev/null 2>&1 || true
    fi
}

fetch_latest_release_tag() {
    local tmp_json
    local tag
    command -v curl >/dev/null 2>&1 || return 1
    tmp_json="$(/usr/bin/mktemp "${TMPDIR:-/tmp}/ecdict-status.XXXXXX")"
    if ! /usr/bin/curl -fsSL --connect-timeout 5 --max-time 10 \
        -H 'Accept: application/vnd.github+json' \
        "$LATEST_API_URL" -o "$tmp_json" 2>/dev/null; then
        /bin/rm -f -- "$tmp_json"
        return 1
    fi
    tag="$(extract_json_tag_name "$tmp_json")"
    /bin/rm -f -- "$tmp_json"
    [[ -n "$tag" ]] || return 1
    printf '%s' "$tag"
}

if [[ "$ACTION" == "status" ]]; then
    user_bundle="$INSTALL_DIR/$DICTIONARY_NAME"
    found=0
    active_ver=""

    if [[ -d "$user_bundle" ]]; then
        ver="$(read_bundle_version "$user_bundle")"
        msg '用户级词典：已安装 v%s（%s）\n' 'User dictionary: installed v%s (%s)\n' "$ver" "$user_bundle"
        found=1
        active_ver="$ver"
    else
        msg '用户级词典：未安装（%s）\n' 'User dictionary: not installed (%s)\n' "$user_bundle"
    fi

    if [[ -d "$SYSTEM_DICTIONARY" ]]; then
        sys_ver="$(read_bundle_version "$SYSTEM_DICTIONARY")"
        msg '系统级词典：已安装 v%s（%s）\n' 'System dictionary: installed v%s (%s)\n' "$sys_ver" "$SYSTEM_DICTIONARY"
        found=1
        # macOS may prefer the system bundle when both exist.
        active_ver="$sys_ver"
    else
        msg '系统级词典：未安装（%s）\n' 'System dictionary: not installed (%s)\n' "$SYSTEM_DICTIONARY"
    fi

    if [[ -d "$user_bundle" && -d "$SYSTEM_DICTIONARY" ]]; then
        msg '警告：同时存在用户级和系统级副本，macOS 可能优先加载系统级旧版，建议只保留一个版本。\n' \
            'Warning: both user and system copies exist; macOS may prefer the system copy. Keep only one.\n'
    elif [[ "$found" -eq 0 ]]; then
        msg '提示：当前未检测到已安装的 ECDICT 词典。\n' 'Hint: no ECDICT dictionary installation was found.\n'
    fi

    if [[ "${ECDICT_SKIP_UPDATE_CHECK:-0}" != "1" ]]; then
        remote_tag=""
        if remote_tag="$(fetch_latest_release_tag)"; then
            remote_ver="$(strip_leading_v "$remote_tag")"
            if [[ "$found" -eq 0 ]]; then
                msg '远端最新版本：v%s（运行安装脚本即可安装）\n' \
                    'Latest GitHub release: v%s (run install.sh to install)\n' \
                    "$remote_ver"
            else
                cmp="$(compare_versions "$active_ver" "$remote_ver")"
                case "$cmp" in
                    0)
                        msg '更新状态：已是最新版本（v%s）\n' \
                            'Update status: up to date (v%s)\n' \
                            "$remote_ver"
                        ;;
                    -1)
                        msg '更新状态：可更新至 v%s（重新运行安装脚本即可升级）\n' \
                            'Update status: update available -> v%s (re-run install.sh to upgrade)\n' \
                            "$remote_ver"
                        ;;
                    1)
                        msg '更新状态：本机版本（v%s）高于远端最新正式版（v%s）\n' \
                            'Update status: local version (v%s) is newer than latest GitHub release (v%s)\n' \
                            "$(strip_leading_v "$active_ver")" "$remote_ver"
                        ;;
                    *)
                        msg '远端最新版本：v%s\n' 'Latest GitHub release: v%s\n' "$remote_ver"
                        ;;
                esac
            fi
        else
            msg '远端最新版本：暂无法获取（离线或 GitHub 不可达，仅展示本机状态）\n' \
                'Latest GitHub release: unavailable (offline or network unreachable; showing local status only)\n'
        fi
    fi
    exit 0
fi

if [[ "$ACTION" == "uninstall" ]]; then
    user_bundle="$INSTALL_DIR/$DICTIONARY_NAME"
    if [[ -d "$user_bundle" ]]; then
        /bin/rm -rf -- "$user_bundle" || fail "无法删除 %s。" "Failed to remove %s." "$user_bundle"
        /usr/bin/touch "$INSTALL_DIR" 2>/dev/null || true
        restart_dictionary_services
        msg '已卸载用户级词典：%s\n' 'Removed user dictionary: %s\n' "$user_bundle"
    else
        msg '未找到用户级词典：%s\n' 'User dictionary not found: %s\n' "$user_bundle"
    fi
    if [[ -d "$SYSTEM_DICTIONARY" ]]; then
        msg '提示：检测到系统级副本 %s，需管理员权限移除：sudo rm -rf "%s"\n' \
            'Note: a system-wide copy still exists at %s. Remove it with administrator privileges: sudo rm -rf "%s"\n' \
            "$SYSTEM_DICTIONARY" "$SYSTEM_DICTIONARY"
    fi
    exit 0
fi

command -v curl >/dev/null 2>&1 || fail "系统中找不到 curl。" "curl was not found on this system."
command -v ditto >/dev/null 2>&1 || fail "系统中找不到 ditto。" "ditto was not found on this system."
command -v shasum >/dev/null 2>&1 || fail "系统中找不到 shasum。" "shasum was not found on this system."

if [[ "$INSTALL_DIR" != "/Library/Dictionaries" && -d "$SYSTEM_DICTIONARY" ]]; then
    fail "检测到系统级旧版 %s。macOS 可能优先加载它；请改用最新 Release 中的 PKG 覆盖更新，或先移除系统级副本。" \
         "Found a system-wide copy at %s. macOS may prefer it over a user install; update using the latest PKG or remove the system copy first." \
         "$SYSTEM_DICTIONARY"
fi

if [[ "${ECDICT_SKIP_SPACE_CHECK:-0}" != "1" ]]; then
    check_path="$INSTALL_DIR"
    while [[ ! -d "$check_path" && "$check_path" != "/" ]]; do
        check_path="$(dirname "$check_path")"
    done
    avail_kb="$(/bin/df -Pk "$check_path" | /usr/bin/awk 'NR==2 { print $4 }')"
    if [[ -n "$avail_kb" && "$avail_kb" =~ ^[0-9]+$ && "$avail_kb" -lt "$MIN_FREE_KB" ]]; then
        fail "磁盘可用空间不足（需至少预留 1.5 GiB 用于下载、解压与旧版备份）。" \
             "Not enough free disk space (at least 1.5 GiB is recommended for download, extraction, and backup)."
    fi
fi

if [[ -n "${ECDICT_RELEASE_API_URL:-}" ]]; then
    API_URL="$ECDICT_RELEASE_API_URL"
elif [[ "$TARGET_VERSION" == "latest" ]]; then
    API_URL="https://api.github.com/repos/$REPOSITORY/releases/latest"
else
    API_URL="https://api.github.com/repos/$REPOSITORY/releases/tags/$TARGET_VERSION"
fi

work_dir="$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/ecdict-install.XXXXXX")"
trap cleanup EXIT INT TERM

release_json="$work_dir/release.json"
checksum_file="$work_dir/SHA256SUMS.txt"
archive_file="$work_dir/dictionary.zip"
extract_dir="$work_dir/extracted"

if [[ "$TARGET_VERSION" == "latest" ]]; then
    msg '正在获取 ECDICT 最新版本信息…\n' 'Fetching latest ECDICT release metadata...\n'
else
    msg '正在获取 ECDICT %s 版本信息…\n' 'Fetching ECDICT %s release metadata...\n' "$TARGET_VERSION"
fi

/usr/bin/curl -fsSL --retry 3 \
    -H 'Accept: application/vnd.github+json' \
    "$API_URL" -o "$release_json" \
    || fail "无法获取 GitHub Release（%s）。请检查网络连接或确认版本标签是否存在。" \
            "Unable to fetch GitHub Release (%s). Check your network connection or verify the tag exists." \
            "$TARGET_VERSION"

zip_url="$(extract_json_asset_url "$release_json" 'ECDICT-macOS-Dictionary-v[0-9.][^"]*\.zip')"
checksum_url="$(extract_json_asset_url "$release_json" 'SHA256SUMS\.txt')"

[[ -n "$zip_url" ]] || fail "目标 Release（%s）中没有找到 macOS ZIP。" "No macOS ZIP asset found in release %s." "$TARGET_VERSION"
[[ -n "$checksum_url" ]] || fail "目标 Release（%s）中没有找到 SHA256SUMS.txt。" "No SHA256SUMS.txt found in release %s." "$TARGET_VERSION"

zip_name="${zip_url##*/}"

msg '正在下载 %s…\n' 'Downloading %s...\n' "$zip_name"
/usr/bin/curl -fL --retry 3 "$zip_url" -o "$archive_file" \
    || fail "词典下载失败。" "Failed to download dictionary archive."
/usr/bin/curl -fsSL --retry 3 "$checksum_url" -o "$checksum_file" \
    || fail "校验文件下载失败。" "Failed to download SHA256SUMS.txt."

expected_hash="$(/usr/bin/awk -v name="$zip_name" '$2 == name { print $1; exit }' "$checksum_file")"
actual_hash="$(/usr/bin/shasum -a 256 "$archive_file" | /usr/bin/awk '{ print $1 }')"

[[ -n "$expected_hash" ]] || fail "校验文件中没有 %s。" "Checksum entry missing for %s." "$zip_name"
[[ "$actual_hash" == "$expected_hash" ]] || fail "SHA-256 校验失败，文件可能不完整。" "SHA-256 verification failed; the download may be corrupted."

msg 'SHA-256 校验通过。\n' 'SHA-256 verification succeeded.\n'
/bin/mkdir -p "$extract_dir"
/usr/bin/ditto -x -k "$archive_file" "$extract_dir" \
    || fail "ZIP 解压失败。" "Failed to extract ZIP archive."

dictionary_path="$(/usr/bin/find "$extract_dir" -maxdepth 2 -type d -name "$DICTIONARY_NAME" -print -quit)"
[[ -n "$dictionary_path" ]] || fail "ZIP 中没有找到完整的 .dictionary 文件夹。" "No valid .dictionary bundle found inside the ZIP."

/bin/mkdir -p "$INSTALL_DIR"
destination="$INSTALL_DIR/$DICTIONARY_NAME"

if [[ -e "$destination" ]]; then
    backup_dir="$INSTALL_DIR/ECDICT Backups"
    timestamp="$(/bin/date '+%Y%m%d-%H%M%S')"
    backup_path="$backup_dir/ECDICT 简明英汉字典-$timestamp.dictionary"
    /bin/mkdir -p "$backup_dir"
    /bin/mv "$destination" "$backup_path"
    msg '旧版本已备份到：%s\n' 'Previous version backed up to: %s\n' "$backup_path"
fi

/usr/bin/ditto --noextattr --norsrc "$dictionary_path" "$destination" \
    || fail "无法复制词典到 %s。" "Failed to copy dictionary to %s." "$INSTALL_DIR"
/usr/bin/touch "$INSTALL_DIR"
restart_dictionary_services

installed_ver="$(read_bundle_version "$destination")"
msg '\n安装完成：v%s（%s）\n' '\nInstallation complete: v%s (%s)\n' "$installed_ver" "$destination"
msg '接下来请打开「词典」App →「设置…」（Command-,）：\n' 'Next, open Dictionary.app -> Settings... (Command-,):\n'
msg '  1. 勾选「ECDICT 简明英汉字典」（可自定义排版风格、密度与底栏显示项）；\n' '  1. Enable "ECDICT 简明英汉字典" (customize typography, density, and details as desired);\n'
msg '  2. 同时保留勾选至少一个 macOS 系统自带词典（确保三指查询生效）；\n' '  2. Keep at least one built-in macOS dictionary enabled (required for Look Up);\n'
msg '  3. 搜索 release 或 take 确认释义与偏好设置正常显示。\n' '  3. Look up "release" or "take" to verify definitions and preferences.\n'

if [[ "$OPEN_MODE" == "always" ]]; then
    /usr/bin/open -a Dictionary >/dev/null 2>&1 || true
    msg '已为您启动「词典」App。\n' 'Launched Dictionary.app.\n'
elif [[ "$OPEN_MODE" == "ask" ]]; then
    if [[ -t 0 && -t 1 ]]; then
        reply=""
        if [[ "$UI_LANG" == "en" ]]; then
            printf 'Open Dictionary.app now? [y/N] '
        else
            printf '是否立即打开「词典」App？[y/N] '
        fi
        if read -r reply; then
            case "$reply" in
                y|Y|yes|YES)
                    /usr/bin/open -a Dictionary >/dev/null 2>&1 || true
                    msg '已为您启动「词典」App。\n' 'Launched Dictionary.app.\n'
                    ;;
            esac
        fi
    else
        msg '提示：可运行 open -a Dictionary 立即打开词典。\n' 'Tip: run "open -a Dictionary" to launch Dictionary.app now.\n'
    fi
fi
