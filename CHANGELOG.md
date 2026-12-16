# Changelog

本文件汇总 ECDICT macOS Dictionary 各发布版本的主要变更。各版本的完整发布说明、安装指引与 SHA-256 校验值见 [`docs/releases/`](docs/releases/)。

## [v2.0.0] - 2026-12-16

完整发布说明：[RELEASE_NOTES_v2.0.0.md](docs/releases/RELEASE_NOTES_v2.0.0.md)

### 新增
- 全新 Apple 原生精装辞书风 UI（牛津黑白灰四级明暗层级、无硬编码页面背景、深色柔和前景与三指查询毛玻璃对比度校调、`ui-serif` 500 Medium 衬线词头、纯牛津竖线 SF `ss07` IPA 音标、`halt` 光学收紧中文分号与 Style C 静默底栏标签）。
- 升级原生 macOS 词典偏好设置至 `version=4`：新增「排版风格」（默认 `Songti SC` 全衬线辞书风 / 可选 `PingFang SC` 现代无衬线正文）、「排版密度」（标准 / 紧凑，完整窗口与三指查询浮窗均生效）及「次要『网络』释义」开关（仅含网络释义的词条始终保留，避免空白）。
- 升级 `scripts/install.sh`：`--status` 增加与远端 GitHub Latest Release 版本对比（离线优雅降级），新增 `--version <tag>` 指定版本安装及 `--open` / `--no-open` 与交互式启动「词典」引导。
- 升级多词条交互式本地预览矩阵（`scripts/generate_release_preview.py` 与 `docs/layout-preview*-vnext.html`），并同步重构双语 README 与 `docs/lookup-preview.md`。

### 修复与改进
- 彻底废除旧版 CSS `order` 续行拆分，改用语义嵌套词性归组；三指查询浮窗采用弹性词性列宽，长词性不与释义相撞，无词性词条不再凭空显示虚线与“领域补充”标题。
- 补全 `un.` / `na.` / `suff.` / `ph.` / `vbl.` 高频词性识别及常见词性中文辅助注释；学科缩写展开扩展至 15 种（新增 `[数]`/`[财]`/`[植]`/`[动]`/`[昆]`），行首已知领域/来源标签渲染为牛津式柔括注；移除双变体音标强行标注“英/美”的推断。
- 规范化 WordNet 英文释义中无点与简写词性（`n`/`v`/`a`/`s`/`r` → `n.`/`v.`/`adj.`/`adv.`），将英文释义偏好键修正为 `display-endef` 以兼容 Apple `SetPrefs.js`。
- 强化 XSLT 1.0 空容器与排版防护：底栏全关或全空时整块省略底栏与分割线，隐藏次要 `[网络]` 后若领域补充节为空则整块省略，索引行单边开关无残留分隔点，底栏词形/大纲/索引单项防止跨行劈裂。
- 按 v2.0 辞书风格重写词典内置 `front_back_matter` 前言与附录页。

## [v1.3.0] - 2026-11-29

完整发布说明：[RELEASE_NOTES_v1.3.0.md](docs/releases/RELEASE_NOTES_v1.3.0.md)

### 新增
- 新增原生 ECDICT CSV 导出支持及 2026-10 社区补丁叠加（`--patch-changes`、`--patch-news`），CSV 构建无需 `readmdict` / `python-lzo`。
- 新增 `scripts/fetch_ecdict_data.py` 上游数据拉取与校验脚本，以及 `scripts/build_release.sh` 一站式构建发布脚本。
- 重做 Dictionary.app 词典偏好设置（`MyDictionary_prefs.html` + `MyDictionary.xsl`），支持按需开关音标、评级徽章、WordNet 英文释义（默认关闭）、词形变化与原型跳转、考试大纲及语料库词频。
- 补齐正式的 `front_back_matter` 词典前言与附录页。
- `scripts/install.sh` 新增 `--status`、`--uninstall`、中英文自动切换（`--lang zh|en`）与 1.5 GiB 剩余空间预检。

### 修复与改进
- 修复历史上 MDX 词频 `(tags frq/bnc)` 顺序颠倒及单边 `-` 占位符无法解析的缺陷，准确显示 `BNC` 与 `当代语料` 排名。
- 扩展领域标签展开至 `[计]`/`[医]`/`[法]`/`[经]`/`[化]`/`[物]`/`[电]`/`[机]`/`[建]`/`[生]`，扩展 `suf.`/`pref.`/`comb.`/`pl.` 词性识别，支持比较级、最高级及可点击词干原型（Lemma）跳转。
- 过滤 XML 1.0 非法控制字符，关闭全部详情偏好时自动隐藏空详情容器与分隔线。
- 将 `CFBundleIdentifier` 统一为固定无版本后缀标识 `com.ecdict.dictionary.concise-english-chinese`（偏好版本升至 `2`）。

## [v1.2.1] - 2026-09-25

完整发布说明：[RELEASE_NOTES_v1.2.1.md](docs/releases/RELEASE_NOTES_v1.2.1.md)

### 改进
- 优化系统 Look Up 首屏预览，优先展示各词性的第一条原始释义，点击“更多”可展开完整详情。
- 修复精简预览导致详情无法展开的问题，完整保留剩余释义、计算机领域说明、词形变化、考试标签与词频。
- Dictionary.app 完整页面按词性组织释义，重复词性下的原始释义行编号展示。
- 规范 IPA 重音、长音符号及中文分隔符，支持词形变化点击查询。
- 更新 README、最新查询预览与界面示意 GIF。

## [v1.1.1] - 2026-08-14

完整发布说明：[RELEASE_NOTES_v1.1.1.md](docs/releases/RELEASE_NOTES_v1.1.1.md)

### 新增
- 新增一行终端命令安装脚本（`install.sh`），支持自动下载、SHA-256 校验与旧版备份。
- 新增 macOS PKG 系统级图形化安装包，将词典安装到 `/Library/Dictionaries/`。
- 新增 `SHA256SUMS.txt`，供脚本与手动校验所有 Release 附件。

### 说明
- 词典正文、索引与排版与 v1.1.0 保持一致。

## [v1.1.0] - 2026-08-14

完整发布说明：[RELEASE_NOTES_v1.1.0.md](docs/releases/RELEASE_NOTES_v1.1.0.md)

### 改进
- 采用 macOS 自适应文字与链接颜色，改善浅色、深色模式及快速查询面板中的对比度。
- 提升音标、词头与释义可读性，修复灰色音标不清晰的问题。
- 将原始 Collins 词频标记转换为 `Collins 1★`–`Collins 5★` 标签，将 Oxford 3000 标记显示为直观标签。
- 优化词头、音标、词性、释义与补充信息的视觉层级。
- 将 XSL、偏好设置页面与图像资源纳入可复现构建流程，并补充词频标签转换自动测试与真实查询效果图。

## [v1.0.1] - 2026-08-14

完整发布说明：[RELEASE_NOTES_v1.0.1.md](docs/releases/RELEASE_NOTES_v1.0.1.md)

### 修复与改进
- 补全访达安装步骤、隐藏目录进入方法、旧测试版清理说明及需同时启用系统自带词典的提示。
- 将源码构建名称统一为“ECDICT 简明英汉字典”。
- 锁定 `readmdict==0.1.1` 与 `python-lzo==1.15` 构建依赖。
- 统一 ECDICT 1.0.28 的 MIT License 来源声明，并清理 ZIP 中的 AppleDouble 和隔离属性元数据。

## [v1.0.0] - 2026-08-14

完整发布说明：[RELEASE_NOTES_v1.0.0.md](docs/releases/RELEASE_NOTES_v1.0.0.md)

### 新增
- 正式首发，基于 ECDICT 1.0.28 数据转换约 340 万条离线英汉词条。
- 支持在 macOS Dictionary.app、右键“查询”与触控板三指轻点中使用。
- 结构化展示词头、音标、词性、中文释义及词频/考试标签，同时提供上游 MDX 文件下载。

[v2.0.0]: https://github.com/343534-code/ecdict-macos-dictionary/releases/tag/v2.0.0
[v1.3.0]: https://github.com/343534-code/ecdict-macos-dictionary/releases/tag/v1.3.0
[v1.2.1]: https://github.com/343534-code/ecdict-macos-dictionary/releases/tag/v1.2.1
[v1.1.1]: https://github.com/343534-code/ecdict-macos-dictionary/releases/tag/v1.1.1
[v1.1.0]: https://github.com/343534-code/ecdict-macos-dictionary/releases/tag/v1.1.0
[v1.0.1]: https://github.com/343534-code/ecdict-macos-dictionary/releases/tag/v1.0.1
[v1.0.0]: https://github.com/343534-code/ecdict-macos-dictionary/releases/tag/v1.0.0
