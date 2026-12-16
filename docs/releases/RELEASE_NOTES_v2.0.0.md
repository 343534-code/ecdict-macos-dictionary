# ECDICT macOS Dictionary v2.0.0

忠实于 ECDICT 原始数据的**极致原生体验大改版**：以 Apple 系统内置牛津英汉词典为标杆全面重构 UI 排版、升级原生 macOS 偏好体系至 `version=4`、精修原数据词性与领域解析、升级安装脚本与内置前言页，并同步改版双语文档。

## 本次更新

### Apple 原生精装辞书风 UI 重构
- **牛津黑白灰四级明暗层级**：彻底告别冗余彩色胶囊与厚重卡片边框，采用纯黑白灰视觉层级，不硬编码页面背景，由 macOS 原生画布驱动浅色 / 深色模式，并对深色主前景与三指查询毛玻璃面板完成实机对比度校调。
- **实机精校字体与排版细节**：采用 `ui-serif` 500 Medium 衬线词头、纯牛津竖线 `| ... |` + SF `ss07` 国际音标、默认 `Songti SC` 全衬线宋体辞书正文（支持一键切换 `PingFang SC` 无衬线）、OpenType `halt` 光学收紧的降噪中文分号，以及 Style C 轻浅底色底栏字段标签（`词形` / `大纲` / `索引`）与防单条跨行劈裂排版。
- **干净的语义嵌套词性归组**：彻底废除旧版 CSS `order` 续行拆分技巧，同词性释义直接按语义嵌套归组（多词性标注 `A. / B.`，单词性省略 `A.`；多义项使用 `① ②`，单义项省略 `①`）。
- **三指查询浮窗紧凑适配**：在系统快速查询面板中自动采用弹性词性列宽（长词性不与中文释义相撞）、隐藏 `A./B.` 与中文词性注释；无词性领域补充行仅在紧跟词性分节后以虚线轻隔，纯无词性词条不再凭空显示虚线或“领域补充”标题。

### macOS 原生偏好设置升级（`version=4`）
在「词典 → 设置…」（`Command-,`）中选中“ECDICT 简明英汉字典”，所有选项均通过 XSLT 1.0 实时生效：
- **排版风格**（`typography`）：默认「全衬线辞书风（`Songti SC` 宋体正文）」，可切换「现代无衬线正文（`PingFang SC`）」。
- **排版密度**（`density`）：支持「标准（默认）」与「紧凑（高信息密度速查）」，在 Dictionary.app 完整窗口与三指查询浮窗中均生效。
- **国际音标**（`pronunciation`）：纯牛津竖线格式 + SF `ss07` IPA，可按需隐藏。
- **释义与详情开关**：
  - 次要「网络」释义（`web`，默认开启）：可隐藏同时具备标准词典释义的 `[网络]` 释义，**仅含网络释义的词条始终保留**，避免空白；
  - 词汇评级（`ranks`，默认开启）：`Oxford 3000` / `Collins 1★–5★`；
  - 英文释义（`endef`，默认关闭）：WordNet 原文英文释义（仅 CSV 构建包含；修正键名为 `display-endef` 以兼容 Apple `SetPrefs.js`）；
  - 词形变化与原型跳转（`inflections`，默认开启）；
  - 考试大纲标签（`exams`，默认开启）；
  - 语料库词频排名（`frequency`，默认开启）：`BNC` / `当代语料`。
- **空容器自动防护**：关闭全部底栏选项时整块省略底栏与顶部分割线；隐藏次要 `[网络]` 后若领域补充节为空则整块省略；「索引」行单边开关绝不残留多余分隔点 `·`。

### 原数据解析精修与忠实性修复
- **高频词性补全与中文注释**：新增识别 `un.`（不可数名词）、`na.`（名词 / 形容词）、`suff.`、`ph.`、`vbl.` 等原生词性（刻意排除 `st.`、`pr.` 避免误判），并在完整窗口提供常见词性中文辅助注释。
- **领域与来源标签柔括注**：将学科缩写展开从 10 种扩展至 15 种（新增 `[数]` 数学、`[财]` 财经、`[植]` 植物、`[动]` 动物、`[昆]` 昆虫），将行首已知领域、来源与语域标签渲染为牛津式柔括注（如 `(计算机)`）。
- **音标与 WordNet 英文词性规范化**：移除双变体音标强行标注“英 / 美”的臆断，忠实呈现多变体牛津竖线音标；自动规范化 WordNet 英文释义中的无点及简写词性标记（`n`/`v`/`a`/`s`/`r` → `n.`/`v.`/`adj.`/`adv.`）。

### 安装脚本、前言页与文档升级
- **`scripts/install.sh` 升级**：`--status` 新增与 GitHub Latest Release 的版本对比（离线优雅降级），新增 `--version <tag>` 指定版本安装，以及 `--open` / `--no-open` 与交互式启动「词典」引导。
- **内置前言页与预览工具**：按 v2.0 辞书风格重写词典内置 `front_back_matter` 前言与附录页；升级多词条交互预览测试矩阵与双语 README。

## 一行命令安装 / 升级

```bash
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash
```

检查当前安装与更新状态：

```bash
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash -s -- --status
```

## 升级提示

- `CFBundleIdentifier` 保持固定无版本标识 `com.ecdict.dictionary.concise-english-chinese` 不变，从 `v1.3.0` 升级后无需重新勾选词典；从 `v1.2.1` 及更早版本升级请在「词典 → 设置…」中重新勾选一次，并务必同时保留勾选至少一个系统自带词典。
- 偏好设置版本号已升级至 `version=4`，建议升级后前往「词典 → 设置…」（`Command-,`）确认并按需微调排版风格、密度与各项内容开关。
- 升级后如三指查询仍显示旧缓存样式，请完全退出并重新打开**发起查询的应用**（例如 Safari 或备忘录）。

## 下载文件与 SHA-256 校验

本版本基于 `skywind3000/ECDICT` 全量 `stardict.csv` 叠加 2026-10 社区修订（`changes.csv` + `news.csv`）编译构建，解压后 `.dictionary` 约 445 MiB。下载后可配合同版本 `SHA256SUMS.txt` 运行 `shasum -a 256 -c SHA256SUMS.txt` 校验：

```text
6cf168185258fc948dae45a0530a0532619b1bae65caa8ebb904b1279a9695be  ECDICT-macOS-Dictionary-v2.0.0.zip
8b635b995b357c458115f5aed2cfbcbf12714ba6373fda97b34815471ad0c588  ECDICT-macOS-Dictionary-v2.0.0.pkg
86b61c991f330472958855ae35303ebc20471b6932bb3f1e06c7875cf1518d74  install.sh
275e71b58fd359bfe649af1cbee533ea81770bdbc53ec4a34567f84720a5751b  ECDICT-MDX-1.0.28.mdx
```

## 验证说明

- 88 项自动化单元测试（含 `xsltproc` XSLT 1.0 全组合偏好变换、空容器防护、WordNet 词性规范化与安装器 CLI 测试）全部通过；Python 语法、词典 XML / XSLT / `MyInfo.plist` 与 4 个 Shell 脚本 `bash -n` 语法校验全部通过。
- 已完成基于上游全量 `stardict.csv` + 2026-10 补丁的本机 Apple DDK 编译、ZIP / PKG / `install.sh` / MDX 打包校验与 macOS Dictionary.app / 三指查询实机验收。

---

## 反馈与下一阶段方向

`v2.0.0` 开源版仍将永久保持免费、离线与无广告。我们正在规划下一阶段的进阶学习能力（例如高频核心词精编例句与双端词库包、以及支持划词 / 离线 OCR / Obsidian & Anki 导出的原生 macOS 伴侣工具）。

如果你愿意花 **1 分钟** 帮助我们排定优先级（填完可选留邮箱领取首批 500 词精编免费体验包），欢迎填写：[v2.0 用户需求问卷（中文）](https://wj.qq.com/s2/29096437/mb3r/) · [English Survey](https://wj.qq.com/s2/29096967/mbz2/)。
