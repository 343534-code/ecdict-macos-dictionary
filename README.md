<div align="center">

# ECDICT macOS Dictionary

**在 Mac 上原生随手查词：约 340 万条 ECDICT 离线英汉词条，Apple 精装辞书风排版，无缝融入 Dictionary.app 与系统三指查询。**

*An offline English–Chinese dictionary for macOS with ~3.4M ECDICT entries, Oxford-inspired typography, and native Dictionary Settings. [Read in English →](README.en.md)*

**简体中文** | [English](README.en.md)

[![CI](https://github.com/343534-code/ecdict-macos-dictionary/actions/workflows/ci.yml/badge.svg)](https://github.com/343534-code/ecdict-macos-dictionary/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/343534-code/ecdict-macos-dictionary?label=release)](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest)
[![Platform](https://img.shields.io/badge/platform-macOS-black)](#核心能力一览)
[![License](https://img.shields.io/github/license/343534-code/ecdict-macos-dictionary)](LICENSE)

[一键安装](#快速开始) · [视觉预览](#视觉预览) · [偏好设置](#偏好设置) · [源码构建](#进阶与源码构建)

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/v2-hero-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/images/v2-hero-light.png">
  <img alt="ECDICT macOS Dictionary v2.0.0 完整词条深浅色排版效果（macOS 原生 WebKit 渲染）" src="docs/images/v2-hero-light.png" width="880">
</picture>

</div>

---

## 快速开始

打开 macOS「终端」，粘贴执行以下一行命令（安装到当前用户 `~/Library/Dictionaries/`，**无需管理员密码**）：

```bash
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash
```

脚本会自动获取最新正式版、校验 SHA-256、预检 1.5 GiB 剩余空间、自动备份旧版并刷新系统查询服务；运行前可随时审查源码 [`scripts/install.sh`](scripts/install.sh)。

> [!IMPORTANT]
> 安装完成后，打开「词典 → 设置…」（`Command-,`），勾选 **ECDICT 简明英汉字典**，并**同时保留勾选至少一个 macOS 系统自带词典**（在部分 macOS 版本上，仅启用第三方词典可能导致查询结果无法显示）。可将其拖到列表前部以优先展示。

常用维护命令：

```bash
# 查看本机安装位置、版本并对比远端最新正式版
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash -s -- --status

# 安装指定正式版本（如 v2.0.0）
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash -s -- --version v2.0.0

# 卸载用户级副本
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash -s -- --uninstall
```

<details>
<summary>其他安装方式（手动 ZIP / 系统级 PKG / 终端手动 / 开启三指轻点 / 欧路等 MDX 导入）</summary>

### 手动 ZIP 安装（推荐替代，无需管理员密码）

1. 从 [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) 下载 `ECDICT-macOS-Dictionary-v<版本>.zip` 并双击解压，得到 `ECDICT 简明英汉字典.dictionary`。
2. 完全退出「词典」App（`Command-Q`）。
3. 在访达菜单选择「前往 → 前往文件夹…」，输入 `~/Library/` 并打开或新建 `Dictionaries` 文件夹。
4. 将整个 `ECDICT 简明英汉字典.dictionary` 复制进去（**不要只复制其中的 `Contents`**）。
5. 重新打开「词典 → 设置…」，勾选本词典并同时保留勾选至少一个系统自带词典，然后搜索 `release` 或 `take` 验证。

### PKG 图形化安装（系统级，需要管理员密码）

1. 从 [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) 下载 `ECDICT-macOS-Dictionary-v<版本>.pkg` 并双击运行。
2. 安装包会将词典安装至 `/Library/Dictionaries/`，供本机所有用户使用；完成后同样在「词典 → 设置…」中启用。
3. **安全提示**：当前 PKG 未使用 Apple Developer Installer 证书签名与公证。若系统阻止打开，请先核对同版本 `SHA256SUMS.txt` 校验值，确认无误后在「系统设置 → 隐私与安全性」中选择「仍要打开」；如介意未签名安装包，请直接使用上方一行命令或 ZIP 安装。

### 终端手动安装已解压的 ZIP

```bash
mkdir -p "$HOME/Library/Dictionaries"
ditto "ECDICT 简明英汉字典.dictionary" \
  "$HOME/Library/Dictionaries/ECDICT 简明英汉字典.dictionary"
killall -9 LookupViewService com.apple.DictionaryServiceHelper 2>/dev/null || true
killall Dictionary 2>/dev/null || true
```

### 启用触控板三指轻点查询

前往「系统设置 → 触控板 → 光标与点按」，开启「查询与数据检测器」并选择「三指轻点」。之后可在 Safari、备忘录、预览等支持系统查询的应用中将光标移至英文单词上三指轻点，或右键选择「查询」。

### 在欧路词典 / GoldenDict / MDict 中使用 MDX

从 [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) 下载 `ECDICT-MDX-1.0.28.mdx`，在对应软件的「词典管理 / 导入词典」中导入并启用即可（本仓库的原生排版与偏好设置仅适用于 macOS `.dictionary` 版本）。

### 清理早期非正式测试版

若此前安装过名称中含“优化版”“高对比版”或“结构化版”的早期测试包，请先在「词典」设置中取消勾选、退出词典，再从 `~/Library/Dictionaries/` 中移走旧文件夹。

</details>

---

## 视觉预览

`v2.0.0` 以 macOS 系统内置牛津英汉词典为视觉标杆全面重构：采用纯黑白灰四级明暗层级、Apple 牛津同款 `ui-serif` 500 Medium 衬线词头、纯牛津竖线 `| ... |` 与 SF `ss07` 国际音标、默认 `Songti SC` 宋体辞书正文（支持切换无衬线）、`halt` 紧凑降噪中文分号与静默底栏标签，彻底告别冗余彩色胶囊与视觉噪点。

### 三指轻点与快速查询

三指查询浮窗自动启用弹性词性列宽紧凑布局，长词性不与释义相撞，首屏快速呈现核心释义，点击「更多」平滑展开完整详情与学习元数据（以下为基于 macOS 原生 WebKit 与生产样式渲染的排版示意动画，非系统录屏）：

<div align="center">
  <img alt="v2.0.0 查询浮窗排版示意动画（macOS 原生 WebKit 渲染，非系统录屏）" src="docs/images/v2-lookup-demo.gif" width="720">
</div>

> 如需在浏览器中交互式检视全套 11 组典型词条样本的亮/暗色、完整窗口与 375px 浮窗排版细节，请参阅 [最新查询页面与多词条 HTML 预览](docs/lookup-preview.md)。

### 与 macOS 系统自带词典排版对照

以下左侧为使用 macOS 原生 WebKit（`WKWebView`）加载 `v2.0.0` 生产 `MyDictionary.css` 与 `MyDictionary.xsl` 渲染的 `take` 词条效果，右侧为同机 `Dictionary.app` 系统自带英汉词典查询 `take` 的实机截取画面：

| ECDICT macOS Dictionary v2.0.0（原生 WebKit 渲染） | macOS 系统自带英汉词典（Dictionary.app 截取） |
| :---: | :---: |
| ![ECDICT v2.0.0 查询 take 的原生 WebKit 渲染效果](docs/images/v2-compare-ecdict.png) | ![macOS 系统自带词典查询 take 的实机截取效果](docs/images/v2-compare-apple.png) |

**底栏索引与词频口径**：

- **`Oxford 3000`**：牛津 3000 核心词汇标记；
- **`Collins 1★–5★`**：柯林斯词频星级，星数越高越常用；
- **`大纲`**：ECDICT 原数据收录的考试大纲标记（`中考`、`高考`、`CET4`、`CET6`、`考研`、`TOEFL`、`IELTS`、`GRE`）；
- **`BNC` / `当代语料`**：分别为英国国家语料库（`bnc`）与 ECDICT 当代语料库（`frq`）的词频排名，数字越小越常见，严格忠实于源数据，不臆造标签也不将 `frq` 混标为 COCA。

---

## 偏好设置

在「词典 → 设置…」（`Command-,`）中选中 **ECDICT 简明英汉字典**，所有选项均通过 XSLT 1.0 实时生效（`version=4`），关闭全部底栏开关时自动隐藏底栏与分割线，绝不残留空横线：

<div align="center">
  <img alt="macOS 原生 WebKit 渲染的 ECDICT v2.0.0 词典设置面板（MyDictionary_prefs.html）" src="docs/images/v2-prefs.png" width="660">
</div>

| 分组 | 偏好选项 | 默认值 | 说明 |
| --- | --- | --- | --- |
| **外观与排版** | **排版风格**（`typography`） | 全衬线辞书风 | 在「全衬线辞书风（`Songti SC` 宋体正文）」与「现代无衬线正文（`PingFang SC`）」之间切换 |
| **外观与排版** | **排版密度**（`density`） | 标准 | 在「标准」与「紧凑（高信息密度速查）」之间切换，完整窗口与三指查询浮窗均生效 |
| **音标** | **国际音标**（`pronunciation`） | 显示 IPA | 纯牛津竖线格式 + SF `ss07` 音标，可一键隐藏；多变体忠实原数据，不臆造英/美归属 |
| **释义与详情** | **次要「网络」释义**（`web`） | 开启 | 可隐藏同时具备标准词典释义的次要 `[网络]` 释义；**仅含网络释义的词条始终保留**，避免空白 |
| **释义与详情** | **词汇评级**（`ranks`） | 开启 | 控制底栏「索引」行中的 `Oxford 3000` 与 `Collins 1★–5★` 评级 |
| **释义与详情** | **英文释义**（`endef`） | 关闭 | 按需开启 WordNet 原文英文释义（仅 CSV 构建包含，自动规范化 WordNet 词性缩写） |
| **释义与详情** | **词形变化与原型跳转**（`inflections`） | 开启 | 控制变形词顶部原型快捷跳转条与底栏「词形」可点击链接 |
| **释义与详情** | **考试大纲标签**（`exams`） | 开启 | 控制底栏「大纲」行（中考 / 高考 / 四六级 / 考研 / TOEFL / IELTS / GRE） |
| **释义与详情** | **语料库词频排名**（`frequency`） | 开启 | 控制底栏「索引」行中的 `BNC` 与 `当代语料` 排名，单边开关不残留多余分隔点 |

### 核心能力一览

| 维度 | 说明 |
| --- | --- |
| **词库规模与来源** | 基于 [skywind3000/ECDICT](https://github.com/skywind3000/ECDICT) 全量 `stardict.csv`（约 340 万条基础记录，涵盖单词、变形、短语与专有名词）叠加 2026-10 上游社区修订（补全 14,915 条中文释义 + 新增 3,286 条词条）；同时保留 1.0.28 MDX 向后兼容 |
| **数据忠实性** | 识别 `un.` / `na.` / `suff.` / `ph.` / `vbl.` 等高频词性并配中文辅助注释，展开 15 种高频学科缩写为牛津式柔括注，忠实保留全部原释义顺序与内容 |
| **查询入口** | macOS `Dictionary.app`、触控板三指轻点、右键「查询」、Spotlight 及支持系统查询的原生应用 |
| **系统要求与体积** | 构建目标 macOS 10.11+；解压后词典包约 **445 MiB**，建议预留至少 **1.5 GiB** 磁盘空间用于下载、解压与旧版备份 |
| **隐私与开源** | 100% 离线运行，无账号、无广告、无常驻进程、无任何遥测；全部导出脚本、CSS、XSLT 偏好与构建流程公开可审查 |
| **跨软件格式** | Release 同步附带上游 `ECDICT-MDX-1.0.28.mdx`，可导入欧路词典、GoldenDict 与 MDict 等软件 |

---

## 延伸生态与演进

- **真人发音衍生版**：如果你需要真人录音、一词多音与查词弹窗发音，可以关注由 [@thisIsZs](https://github.com/thisIsZs) 基于本项目维护的 [ECDICT 英汉发音词典](https://github.com/thisIsZs/ecdict-audio-dictionary)。
- **语义重构实验线**：本仓库同时在 `semantic_cleanup/` 独立推进面向英语学习者的离线语义重构层，在不覆盖 ECDICT 原始数据的前提下探索高质量词义重组与双语例句方案。当前 `v2.0.0` 正式版仍以忠实原数据渲染为主；详见 [语义重构架构](docs/semantic-architecture.md)。

---

## 进阶与源码构建

<details>
<summary>Release 下载附件说明与 SHA-256 校验</summary>

前往 [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) 获取对应文件：

| 文件 | 用途 |
| --- | --- |
| `ECDICT-macOS-Dictionary-v<版本>.zip` | 用户级 ZIP 安装包，无需管理员密码（推荐） |
| `ECDICT-macOS-Dictionary-v<版本>.pkg` | 系统级图形化安装包，需管理员密码（未签名、未公证） |
| `ECDICT-MDX-1.0.28.mdx` | 上游官方 MDX，适用于欧路词典、GoldenDict、MDict 等 |
| `install.sh` | 一行命令安装脚本（支持 `--status`、`--version`、`--open`/`--no-open`、`--uninstall`、`--lang`） |
| `SHA256SUMS.txt` | 当前 Release 全部附件的 SHA-256 校验清单 |

下载同一 Release 的 `SHA256SUMS.txt` 后，在下载目录运行：

```bash
shasum -a 256 -c SHA256SUMS.txt
```

仅下载部分附件时，未下载文件提示找不到属于正常现象，确认已下载文件均显示 `OK` 即可。

</details>

<details>
<summary>升级、卸载与常见问题（FAQ）</summary>

### 升级与无缝保留设置

- 请用与旧版相同的安装方式升级：用户级副本重新执行一行命令即可自动备份并覆盖；系统级（PKG）副本请下载新版 PKG 覆盖安装。
- 自 `v1.3.0` 起，`CFBundleIdentifier` 已固定为 `com.ecdict.dictionary.concise-english-chinese`，从 `v1.3.0` 升级到 `v2.0.0` 无需重新勾选词典；若从 `v1.2.1` 及更早版本升级，请在「词典 → 设置…」中重新勾选一次。
- 若三指查询仍显示旧版样式，请完全退出并重新打开**发起查询的应用**（例如 Safari 或备忘录）；仅重启「词典」不一定能刷新宿主应用持有的旧索引。必要时注销后重新登录，请勿手动删除整个系统缓存目录。
- 请避免同时保留 `/Library/Dictionaries/` 与 `~/Library/Dictionaries/` 两个副本，否则 macOS 可能优先加载系统级旧版（可用 `install.sh --status` 一键排查）。

### 卸载

- **用户级安装**：运行 `curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash -s -- --uninstall`，或在「词典」设置中取消勾选、退出词典后，将 `~/Library/Dictionaries/ECDICT 简明英汉字典.dictionary` 移至废纸篓。
- **系统级（PKG）安装**：在「词典」设置中取消勾选、退出词典后，移除 `/Library/Dictionaries/ECDICT 简明英汉字典.dictionary`（需管理员权限）。

### 常见问题

- **安装后在词典里找不到**：确认复制的是完整 `.dictionary` 文件夹且位于 `~/Library/Dictionaries/`，完全退出（`Command-Q`）并重开「词典」，在「词典 → 设置…」列表底部手动勾选。
- **能看到 ECDICT，但查询无结果**：在「词典 → 设置…」中确认已勾选 ECDICT，并**同时勾选至少一个 macOS 系统自带词典**，再完全退出并重开「词典」。这是部分 macOS 版本加载第三方词典的兼容性要求，并非需要联网。
- **三指查询没有显示 ECDICT**：系统查询只使用已启用的词典来源；请勾选本词典并将其拖到列表靠前位置，关闭当前浮窗后重新触发。
- **为什么安装包与词典体积较大**：词典离线内含约 340 万条完整源记录与全文索引，解压后约 445 MiB 属于正常体积。

</details>

<details>
<summary>从源码构建与本地 CI 测试</summary>

### 方式 A：从上游 CSV + 2026-10 社区补丁构建（推荐，无需 LZO）

CSV 导出仅依赖 Python 3 标准库，无需编译 `readmdict` 或 `python-lzo`：

```bash
# 1. 拉取上游全量数据集（stardict 340 万或 ecdict 76 万）及 2026-10 社区补丁
python3 scripts/fetch_ecdict_data.py --dataset stardict --include-patches --extract

# 2. 一键导出 XML、流式校验、Apple DDK 编译并打包 ZIP / PKG / SHA256SUMS.txt
./scripts/build_release.sh \
  --source-csv data/ecdict/stardict.csv \
  --patch-changes data/ecdict/changes.csv \
  --patch-news data/ecdict/news.csv
```

可通过环境变量指定本机 Apple Dictionary Development Kit 路径：

```bash
DICT_BUILD_TOOL_DIR="/path/to/Dictionary Development Kit" ./scripts/build_release.sh ...
```

### 方式 B：从历史 ECDICT 1.0.28 MDX 构建

```bash
brew install lzo
python3 -m pip install -r requirements.txt
./scripts/build_release.sh --source-mdx "简明英汉字典增强版.mdx"
```

> Apple 已不再面向普通用户维护 Dictionary Development Kit，构建工具不包含在本仓库中，完整编译需要较长时间与数 GB 临时空间。

### 本地运行测试与 CI 检查

运行单测无需 LZO 或 Apple DDK（安装 `xsltproc` 可执行完整 XSLT 1.0 偏好变换测试）：

```bash
python3 -m pip install -r requirements-semantic.txt
python3 -m compileall -q scripts semantic_cleanup tests
python3 -c "import plistlib, xml.etree.ElementTree as ET; [ET.parse(p) for p in ('dictionary-source/MyInfo.plist', 'dictionary-source/MyDictionary.xsl', 'dictionary-source/MyDictionary_prefs.html')]; assert plistlib.load(open('dictionary-source/MyInfo.plist', 'rb')).get('CFBundleShortVersionString')"
python3 -m unittest discover -s tests -v
bash -n scripts/install.sh scripts/build_pkg.sh scripts/build_release.sh packaging/scripts/postinstall
shellcheck scripts/install.sh scripts/build_pkg.sh scripts/build_release.sh packaging/scripts/postinstall
```

完整开发与贡献流程见 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [CHANGELOG.md](CHANGELOG.md)。

</details>

<details>
<summary>仓库结构一览</summary>

```text
.github/                   GitHub Actions CI 工作流与 Issue 模板
dictionary-source/         样式、XSLT 偏好规则、偏好界面、Info.plist 与 Makefile
packaging/                 PKG 安装包脚本（postinstall）
scripts/                   CSV/MDX 导出、上游拉取、预览生成、一键安装与发布打包脚本
semantic_cleanup/          离线语义重构层契约、规则、批处理与校验代码
tests/                     导出测试、XSLT 偏好与安装器测试、语义 Schema 测试
docs/                      查询预览页、实机截图、架构文档与各版本发布说明（docs/releases/）
CHANGELOG.md               各版本变更汇总
CONTRIBUTING.md            贡献与本地检查指南
requirements.txt           历史 MDX 构建所需的 Python 依赖（CSV 模式不需要）
requirements-semantic.txt  测试与语义校验所需的 Python 依赖
LICENSE                    ECDICT 保留的 MIT License
NOTICE                     数据来源与非官方声明
```

</details>

---

## 参与演进与反馈

ECDICT macOS Dictionary 的开源版本将始终保持 **MIT 开源、完全离线、无广告**。

- **下一阶段需求调研（约 1 分钟）**：我们正在评估高频核心词精编例句包（`.dictionary` + `.mdx`）与轻量原生 macOS 伴侣工具（划词 / 离线 OCR / Obsidian & Anki 同步）等后续方向，欢迎填写 [简短需求问卷](https://wj.qq.com/s2/29096437/mb3r/) 告诉我们你最在意的功能（选填邮箱可优先领取后续 500 词精编免费体验包）。
- **支持开源维护**：如果这本词典省下了你不少查词时间，欢迎点亮右上角 Star，或通过 GitHub Issues 反馈词条与排版建议。

---

## 来源与许可证

词典数据来自 [skywind3000/ECDICT](https://github.com/skywind3000/ECDICT)（含 1.0.28 及后续社区修订）。本仓库保留上游 `Copyright (c) 2017 Linwei` 的 [MIT License](LICENSE) 许可声明（详见 [NOTICE](NOTICE)）；历史 MDX 内嵌说明另外将数据描述为“MIT / CC”双协议，但未指明具体 CC 版本，本仓库以已保留的 MIT 文本作为再分发依据，转换脚本与排版修改同样按 MIT License 提供。

本项目是非官方转换版本，与 Apple Inc. 及 ECDICT 原作者均无隶属、合作或背书关系。词典内容按原许可证“按原样”提供，不保证所有释义均准确或适合专业用途。
