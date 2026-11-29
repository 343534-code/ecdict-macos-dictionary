# ECDICT macOS Dictionary

**简体中文** | [English](README.en.md)

[![CI](https://github.com/343534-code/ecdict-macos-dictionary/actions/workflows/ci.yml/badge.svg)](https://github.com/343534-code/ecdict-macos-dictionary/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/343534-code/ecdict-macos-dictionary?label=release)](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest)
[![Platform](https://img.shields.io/badge/platform-macOS-black)](#系统要求)
[![License](https://img.shields.io/github/license/343534-code/ecdict-macos-dictionary)](LICENSE)

**在 Mac 上随手查词：约 340 万条 ECDICT 英汉词条，离线可用，融入系统查询。**

为阅读英文资料、写作、编程和英语学习提供随手可用的中文释义。安装到 Apple 自带的“词典”后，即可在 Dictionary.app 或支持系统“查询”的应用中查词，无需为每次查询打开浏览器。

*An offline English–Chinese dictionary for macOS, with around 3.4 million ECDICT entries in Dictionary.app and system Look Up. [Read the English guide →](README.en.md)*

![三指查询 Demo：精简首屏，点击更多展开完整详情（界面示意动画，非系统录屏）](docs/images/lookup-demo-v121.gif)

> **界面示意动画，非系统录屏。** 演示 v1.2.1 的“首屏看释义 → 点击更多看详情”。具体高度、字号与展开方式由 macOS 和查询应用决定。[查看最新查询页面](docs/lookup-preview.md)。

安装完成后，查词无需联网、注册账号或运行额外的常驻程序。右键“查询”和触控板三指轻点的可用性取决于应用、设备与系统设置。

[下载最新版](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) · [安装指南](#macos-安装流程) · [常见问题](#常见问题) · [从源码构建](#从源码构建)

> [!TIP]
> 🔊 想要真人发音？可以试试 [ECDICT 英汉发音词典](https://github.com/thisIsZs/ecdict-audio-dictionary)（由 [@thisIsZs](https://github.com/thisIsZs) 维护）。它在本项目的基础上加入了真人录音、一词多音和查词弹窗发音。

> [!NOTE]
> 项目正在建设面向英语学习者的语义重构层：它会在不改写 ECDICT 原始数据的前提下，为经过审核的高价值词条提供按英文语义重新组织的释义、简短英文解释和至多一条例句。当前 Release 仍以稳定的原始数据渲染为主；详见[语义重构架构](docs/semantic-architecture.md)。

> [!IMPORTANT]
> 首次启用时，除了勾选“ECDICT 简明英汉字典”，还需在“词典”设置中至少勾选一个 macOS 系统自带词典。在部分 macOS 版本上，只启用第三方词典可能无法正常显示查询结果。

## 一行命令安装（推荐）

打开“终端”，粘贴下面一整行并按回车：

```bash
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash
```

脚本会从 GitHub Releases 下载最新版、核对 SHA-256、预检磁盘空间、备份同名旧版，并安装到当前用户的 `~/Library/Dictionaries/`，不需要管理员密码。脚本支持中英文自动切换，并提供 `--status`（查看安装状态）与 `--uninstall`（卸载用户级副本）选项；运行前可先审查 [`scripts/install.sh`](scripts/install.sh)。

## 三步安装

1. 从 [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) 下载 ZIP 并解压。
2. 把整个 `ECDICT 简明英汉字典.dictionary` 复制到 `~/Library/Dictionaries/`。
3. 打开 Mac“词典”→“设置…”（`Command-,`），勾选 ECDICT，并**同时勾选至少一个系统自带词典**。

首次安装、旧版清理和故障排查请参阅下方的[macOS 安装流程](#macos-安装流程)。

## 产品介绍

ECDICT macOS Dictionary 将 [skywind3000/ECDICT](https://github.com/skywind3000/ECDICT) 词库（支持最新上游 CSV + 2026-10 社区中文释义修订，并兼容 1.0.28 MDX）转换为 Apple `Dictionary.app` 可读取的 `.dictionary` 格式，针对完整词典页面与快速查询浮窗优化排版，并在“词典 → 设置…”中提供原生偏好开关。

快速查询先展示各词性的第一条原始释义，便于阅读时迅速把握词义；展开“更多”可继续查看剩余释义及源数据中已有的词形变化、原型跳转、考试标签与词频信息。约 340 万条记录涵盖单词、变形、短语和专有名词，并不等同于 340 万个独立常用单词；不同词条包含的字段也有所不同。

| 项目 | 说明 |
| --- | --- |
| 词典数据 | ECDICT（约 340 万条基础词条，支持叠加 2026-10 上游 14,915 条补全释义与 3,286 条新词条） |
| 查询方式 | Dictionary.app、三指轻点、右键“查询”及部分系统文本服务 |
| 词条内容 | 词头、音标、词性、中文释义，以及可选英文释义（WordNet）、可点击词形变化/原型跳转、考试标签与 BNC/当代语料词频 |
| 偏好设置 | 在“词典 → 设置…”中自由开关音标、评级徽章、英文释义、词形变化、考试标签与语料库词频 |
| 运行方式 | 完全离线，无账号、无广告、无常驻进程 |
| 其他格式 | 同时提供 MDX，可导入欧路词典、GoldenDict 和 MDict 等软件 |

## 实际查询效果

**v1.3.0：** 延续“首屏看释义 → 点击更多看详情”的紧凑层次；新增原生 Dictionary.app 偏好设置（支持自由开关音标、评级徽章、WordNet 英文释义、词形变化与原型跳转、考试大纲与词频），纠正 `BNC` 与 `当代语料` 词频对应顺序并支持单边词频显示，扩展 10 种常见学科领域标签（`[计算机]`/`[医学]`/`[法律]`/`[化学]` 等）。

以下为历史 v1.2.0 截图对照，最新 v1.3.0 布局见[查询页面](docs/lookup-preview.md)。

| ECDICT | macOS 系统自带词典 |
| --- | --- |
| ![ECDICT v1.2.0 查询 take 的实际效果](docs/images/dictionary-app-take-v120.jpg) | ![macOS 系统自带词典查询 take 的效果](docs/images/apple-dictionary-take.jpg) |

> 两张截图均来自同一台 Mac 上的实际 Dictionary.app 查询，没有使用模拟或生成界面。ECDICT 在紧凑布局中直接展示评级、词形变化、考试大纲与词频排名。

安装后可通过以下入口查词：

- macOS 自带“词典”应用；
- 在支持的应用中选中单词后使用“查询”；
- 触控板三指轻点查询；
- 右键菜单中的“查询”；
- Spotlight 和部分系统级文本服务。

### 主要特点

- **融入阅读流程**：在 Dictionary.app 中浏览完整词条，或在支持的应用里通过右键、三指轻点调用系统查询。
- **先看释义，再看细节**：快速查询首屏保持精简，展开后查看其余内容；完整页面按词性组织释义。
- **原生偏好自定义**：在 macOS“词典 → 设置…”中一键显示或隐藏音标、评级徽章、WordNet 英文释义（默认关闭）、词形变化与原型跳转、考试大纲与语料库词频。
- **学习信息集中呈现**：保留源数据中的音标、Oxford/Collins 标记、可点击词形/原型跳转、考试标签和 BNC/当代语料词频，减少来回查找。
- **离线使用，无额外负担**：数据保存在本机，无账号、无广告，不收集使用数据，也不需要额外的常驻进程。
- **来源与构建可审查**：公开 CSV/MDX 转换脚本、样式、XSLT 偏好规则和构建配置，保留上游数据来源与许可证说明。

### 徽章怎么看

- `Oxford 3000` 表示该词属于牛津 3000 核心词汇；
- `Collins 1★–5★` 表示柯林斯词频星级，星数越高通常越常用；
- `中考`、`高考`、`CET4` 等标签表示 ECDICT 原数据收录的考试大纲标记；
- `BNC #60` 和 `当代语料 #80` 分别是该词在英国国家语料库（BNC）与 ECDICT 当代语料库（`frq`）中的词频排名，数字越小表示越常见。

> 标签忠实反映原数据：例如 `two` 的 `(中高 80/60)` 对应 `BNC #60`、`当代语料 #80` 以及“中考”、“高考”，不会凭空增加 CET4。

## 系统要求

- macOS 10.11 或更高版本（构建目标；未逐一验证所有历史版本）；
- 安装后约占 424 MiB；建议预留至少 1.5 GB 空间用于下载、解压与旧版备份；
- 一行命令和 ZIP 安装不需要管理员密码；PKG 系统级安装需要管理员密码。

## 下载文件说明

请前往仓库的 [Releases](../../releases) 页面：

| 文件 | 用途 |
| --- | --- |
| `ECDICT-macOS-Dictionary-v<版本>.zip` | 用户级 ZIP 安装包，无需管理员密码（推荐） |
| `ECDICT-macOS-Dictionary-v<版本>.pkg` | 系统级图形化安装包，需要管理员密码（未签名、未公证） |
| `ECDICT-MDX-1.0.28.mdx` | 上游官方 MDX，适用于欧路词典、GoldenDict、MDict 等 |
| `install.sh` | 一行命令使用的开源安装脚本（支持 `--status`、`--uninstall`、`--lang`） |
| `SHA256SUMS.txt` | Release 附件的 SHA-256 校验值 |

### SHA-256 校验值

请下载同一 Release 的 `SHA256SUMS.txt`，在下载目录运行 `shasum -a 256 -c SHA256SUMS.txt`。仅下载部分附件时，未下载文件会提示找不到；核对你实际下载文件的结果即可。

## macOS 安装流程

### 安装前清理旧测试版（如果安装过）

1. 完全退出 macOS“词典”应用，不要只关闭窗口。
2. 在“词典”设置中取消勾选以前安装的 ECDICT 版本。
3. 前往 `~/Library/Dictionaries/`，移走名称中含“优化版”、“高对比版”或“结构化版”的旧 `.dictionary` 文件夹。

首次安装可直接跳过本节。

### 方法一：一行命令安装（推荐）

打开“终端”，执行：

```bash
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash
```

脚本会自动完成下载、SHA-256 校验、旧版备份和用户级安装。完成后仍需打开“词典”→“设置…”，勾选 ECDICT 和至少一个系统自带词典。

> 如果以前通过 PKG 安装过系统级版本，脚本会检测 `/Library/Dictionaries/` 中的旧副本并停止，以免系统级旧版遮蔽用户级新版。此时请直接下载最新 PKG 覆盖更新。

### 方法二：通过访达安装

1. 下载最新版的 `ECDICT-macOS-Dictionary-v<版本>.zip`。
2. 双击 ZIP 文件解压，得到 `ECDICT 简明英汉字典.dictionary`。
3. 完全退出 macOS“词典”应用（按 `Command-Q`）。
4. 在访达菜单中选择“前往”→“前往文件夹…”。
5. 输入 `~/Library/` 并按回车。
6. 打开其中的 `Dictionaries` 文件夹；如果不存在，请新建一个名为 `Dictionaries` 的文件夹。
7. 将整个 `ECDICT 简明英汉字典.dictionary` 复制进去，**不要只复制其中的 `Contents`**。
8. 重新打开 macOS“词典”，然后打开“词典”→“设置…”。
9. 在列表底部找到并勾选“ECDICT 简明英汉字典”。
10. **必须同时勾选至少一个 macOS 系统自带词典**，例如系统提供的英语词典或英汉词典。在部分 macOS 版本上，只勾选 ECDICT 可能无法显示释义。
11. 可将 ECDICT 拖到列表前部，使系统查询优先显示本词典。
12. 再次完全退出并重新打开“词典”，搜索 `two` 确认可以正常显示释义。

### 方法三：通过 PKG 图形化安装

1. 从 Releases 下载最新版的 `ECDICT-macOS-Dictionary-v<版本>.pkg`。
2. 双击安装包，并按提示输入管理员密码。
3. 安装包会把词典放入系统级 `/Library/Dictionaries/`，供这台 Mac 的用户使用。
4. 打开“词典”→“设置…”，勾选 ECDICT，并同时勾选至少一个系统自带词典。

> [!WARNING]
> 当前 PKG 没有使用 Apple Developer Installer 证书签名。如果 macOS 阻止打开，请确认文件来自本仓库 Release 且 SHA-256 与上方一致，然后在“系统设置”→“隐私与安全性”中选择“仍要打开”。介意未签名安装包时，请使用一行命令或 ZIP 安装。

### 方法四：手动使用终端安装已解压的 ZIP

解压后执行：

```bash
mkdir -p "$HOME/Library/Dictionaries"
ditto "ECDICT 简明英汉字典.dictionary" \
  "$HOME/Library/Dictionaries/ECDICT 简明英汉字典.dictionary"
killall -9 LookupViewService com.apple.DictionaryServiceHelper 2>/dev/null || true
killall Dictionary 2>/dev/null || true
```

随后打开“词典”→“设置…”，勾选该词典，并**同时勾选至少一个系统自带词典**。再次完全退出并重新打开“词典”，搜索 `two` 测试。

## 启用三指查询

1. 打开“系统设置”。
2. 进入“触控板”→“光标与点按”。
3. 开启“查询与数据检测器”。
4. 将操作方式设置为“三指轻点”。
5. 在 Safari、备忘录、TextEdit 或其他支持系统查询的应用中，把指针移到英文单词上并用三指轻点。

若查询浮窗没有显示本词典，请先确认它已在“词典”设置中勾选，并尝试将其拖到其他词典之前。

## 在欧路词典等软件中使用 MDX

1. 下载 `ECDICT-MDX-1.0.28.mdx`。
2. 在目标软件中打开“词典管理”或“导入词典”。
3. 选择下载的 `.mdx` 文件。
4. 启用词典并根据需要调整查询优先级。

不同软件的菜单名称可能不同，请参考对应软件的导入说明。

## 更新版本

1. 先确认旧版的安装位置：ZIP/一行命令通常在 `~/Library/Dictionaries/`，PKG 在 `/Library/Dictionaries/`。
2. 用与旧版相同的方式更新：用户级版可再次运行一行命令；系统级版请运行新 PKG。
3. 完全退出并重新打开“词典”，确认 ECDICT 已勾选（从 v1.2.1 升级到 v1.3.0 时因 `CFBundleIdentifier` 切换为固定标识，需重新勾选一次；后续升级自动保留）。
4. 查询 `release`，点击“更多”，确认能看到第二条名词释义、词形变化、考试标签与 `BNC #1232 · 当代语料 #1120` 词频；也可以在“词典 → 设置…”中自由调整词典偏好显示项。

如果三指查询仍显示旧版页面，请先保存工作，完全退出并重新打开**发起查询的应用**（例如浏览器或文本编辑）。仅重启“词典”或查询服务不一定能刷新该应用持有的旧索引。必要时注销后重新登录；不要直接删除整个系统缓存目录。
如果同名旧版仍被缓存，可先将旧版取消勾选，退出“词典”，再安装新版。
如果同时存在 `/Library/Dictionaries/` 和 `~/Library/Dictionaries/` 两个同名副本，Dictionary.app 可能优先显示系统级副本；请只保留一个正式版本。

## 卸载

可通过安装脚本一键卸载用户级副本（`bash scripts/install.sh --uninstall`），或手动卸载：

1. 打开“词典”→“设置…”，取消勾选本词典。
2. 退出“词典”。
3. 在访达中前往安装位置：ZIP/一行命令通常为 `~/Library/Dictionaries/`，PKG 为 `/Library/Dictionaries/`（移除系统级副本可能需要管理员密码）。
4. 将对应 `.dictionary` 文件夹移到废纸篓。
5. 重新打开“词典”。

## 常见问题

### 安装后找不到词典

- 确认复制的是完整 `.dictionary` 文件夹；
- 确认路径是当前用户的 `~/Library/Dictionaries/`；
- 完全退出并重新打开“词典”；
- 在“词典”→“设置…”列表底部查找并手动勾选；
- 必要时注销并重新登录 macOS。

### 能看到 ECDICT，但查询不正常

- 打开“词典”→“设置…”；
- 确认“ECDICT 简明英汉字典”已勾选；
- 再至少勾选一个 macOS 系统自带词典；
- 完全退出“词典”并重新打开，然后再次查询。

这是部分 macOS 版本加载第三方词典时的兼容性要求，不代表 ECDICT 需要联网。

如果仍无法显示释义，请检查 `~/Library/Dictionaries/` 中是否还存在以前的 ECDICT 测试版；移走旧版后，再次完全退出并重新打开“词典”。

### 三指查询没有出现 ECDICT

系统查询只使用“词典”设置中已启用的来源。请勾选本词典，并将它拖到靠前位置。已经打开的查询浮窗不会即时刷新，需要关闭后重新触发。

### 音标颜色与 Dictionary.app 不完全一致

macOS 的三指查询浮窗会过滤或覆盖第三方词典的部分 CSS。Dictionary.app 中能看到完整排版；快速查询浮窗中的颜色可能随系统版本和外观模式变化。

### 为什么安装包很大

词典包含约 340 万条源记录及离线正文。解压后的 `.dictionary` 约 424 MiB（历史参考值，随数据版本略有波动），属于正常体积。

## 从源码构建

### 方式 A：从上游 CSV + 2026-10 补丁构建（推荐，无需 LZO）

CSV 导出仅需 Python 3 标准库，无需安装 `readmdict` 或编译 `python-lzo`：

```bash
# 1. 拉取上游数据集（stardict 340 万全量压缩包或 ecdict 76 万基础版）及 2026-10 社区补丁
python3 scripts/fetch_ecdict_data.py --dataset stardict --include-patches --extract

# 2. 一键导出 XML、使用 Apple DDK 编译 .dictionary 并打包 ZIP / PKG / SHA256SUMS.txt
./scripts/build_release.sh \
  --source-csv data/ecdict/stardict.csv \
  --patch-changes data/ecdict/changes.csv \
  --patch-news data/ecdict/news.csv
```

如果本地的 Apple Dictionary Development Kit 不在默认路径，可通过环境变量覆盖：

```bash
DICT_BUILD_TOOL_DIR="/path/to/Dictionary Development Kit" ./scripts/build_release.sh ...
```

### 方式 B：从历史 ECDICT 1.0.28 MDX 构建

如需兼容旧版 MDX 源文件，需先安装 LZO 系统库与已锁定的 Python 依赖：

```bash
brew install lzo
python3 -m pip install -r requirements.txt
./scripts/build_release.sh --source-mdx "简明英汉字典增强版.mdx"
```

也可分步执行 `python3 scripts/export_ecdict_styled.py <SOURCE> dictionary-source/ECDICT-styled.xml` 与 `make -C dictionary-source all`。完整构建需要较长时间和数 GB 临时磁盘空间。

Apple 已不再面向普通用户维护 Dictionary Development Kit，因此不同 macOS 版本的构建兼容性可能有所差异。Apple 开发工具本身不包含在本仓库中。

## 本地运行测试

运行单元测试与校验无需 LZO 或 Apple Dictionary Development Kit，只需安装 `requirements-semantic.txt`（可选安装 `xsltproc` 运行真实 XSLT 偏好变换测试）：

```bash
python3 -m pip install -r requirements-semantic.txt
python3 -m unittest discover -s tests -v
```

如需运行与 GitHub Actions CI 一致的完整静态检查：

```bash
python3 -m compileall -q scripts semantic_cleanup tests
python3 -c "import plistlib, xml.etree.ElementTree as ET; [ET.parse(p) for p in ('dictionary-source/MyInfo.plist', 'dictionary-source/MyDictionary.xsl', 'dictionary-source/MyDictionary_prefs.html')]; assert plistlib.load(open('dictionary-source/MyInfo.plist', 'rb')).get('CFBundleShortVersionString')"
bash -n scripts/install.sh scripts/build_pkg.sh scripts/build_release.sh packaging/scripts/postinstall
shellcheck scripts/install.sh scripts/build_pkg.sh scripts/build_release.sh packaging/scripts/postinstall
```

更多开发与提交规范见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## 项目结构

```text
.github/                 GitHub Actions CI 工作流与 Issue 模板
dictionary-source/       样式、XSLT 偏好规则、偏好界面、Info.plist 和 Makefile
packaging/               PKG 安装包脚本（postinstall）
scripts/                 CSV/MDX 数据加载与导出、上游拉取、一键安装与发布打包脚本
semantic_cleanup/        AI 语义重构的数据契约、规则、批处理与校验层
tests/                   单元测试、CSV/补丁导出测试、XSLT 偏好测试与 schema 校验测试
docs/                    查询预览、架构文档与各版本发布说明（docs/releases/）
CHANGELOG.md             各版本变更汇总
CONTRIBUTING.md          贡献与本地检查指南
requirements.txt         历史 MDX 构建所需的 Python 依赖（CSV 模式不需要）
requirements-semantic.txt  测试与语义校验所需的 Python 依赖
LICENSE                  ECDICT 的 MIT License
NOTICE                   数据来源和非官方声明
```

## 来源与许可证

词典数据来自 [skywind3000/ECDICT](https://github.com/skywind3000/ECDICT)（含 1.0.28 及后续社区修订）。本仓库保留上游 `Copyright (c) 2017 Linwei` 的 MIT License 许可声明；历史 MDX 内嵌说明另外将数据描述为“MIT / CC”双协议，但未指明具体 CC 版本。本仓库以已保留的 MIT 文本作为再分发依据，转换脚本和排版修改也按同一 MIT License 提供。

本项目是非官方转换版本，与 Apple Inc. 及 ECDICT 原作者均无隶属、合作或背书关系。词典内容按原许可证“按原样”提供，不保证所有释义均准确或适合专业用途。
