# ECDICT macOS Dictionary v1.3.0

接入上游最新 CSV 词库与 2026-10 社区释义修订，重做真正可用的 macOS 词典偏好设置，并修复历史词频顺序与单边词频解析问题。

## 本次更新

### 上游最新词库与 CSV 构建支持
- 新增原生 ECDICT CSV（`stardict.csv` / `ecdict.csv`）导出支持及补丁叠加参数（`--patch-changes`、`--patch-news`），可直接同步 `skywind3000/ECDICT` 2026-10-24 合并的社区修订（补全 14,915 条缺失中文释义 + 新增 3,286 条词条）。
- CSV 模式零 C 扩展依赖，不再需要编译 `readmdict` 和 `python-lzo`；同时完整保留对 `ECDICT 1.0.28` MDX 的向后兼容。
- 新增 `scripts/fetch_ecdict_data.py` 辅助下载与校验上游数据集，并新增一站式构建发布脚本 `scripts/build_release.sh`。

### 真正可用的 macOS 词典偏好设置与前言页
- 移除“词典 → 设置…”中此前无效的 Apple DDK 示例模板选项，替换为 6 项真实生效的 XSLT 1.0 偏好开关：
  - 音标显示 / 隐藏（默认显示）；
  - 评级徽章（Oxford 3000 / Collins 星级，默认开启）；
  - 英文释义（WordNet 原文，仅 CSV 构建包含，默认关闭）；
  - 词形变化与原型跳转（默认开启）；
  - 考试大纲标签（默认开启）；
  - 语料库词频排名（默认开启）。
- 关闭所有附加详情选项时自动省略空详情容器与分隔线，不残留多余空白或横线。
- 补齐正式的 `front_back_matter` 词典“前言与附录”说明页。
- 将 `CFBundleIdentifier` 统一为无版本后缀的稳定标识 `com.ecdict.dictionary.concise-english-chinese`（配合偏好 `version=2`），今后升级将自动保留用户的勾选排序与偏好设置。

### 数据准确性修复与排版增强
- 修复历史上 MDX 词频括号 `(tags frq/bnc)` 顺序颠倒的缺陷：准确对应为 `BNC` 与 `当代语料`（例如 `two` 现正确显示 `BNC #60 · 当代语料 #80`）。
- 修复仅单边有词频排名（如 `Taliban` 的 `(6947/-)` 或 `(-/8906)`）时无法解析的问题。
- 领域标签展开覆盖常见学科缩写：`[计]`、`[医]`、`[法]`、`[经]`、`[化]`、`[物]`、`[电]`、`[机]`、`[建]`、`[生]`。
- 增强词形与词性解析：新增 `suf.`、`pref.`、`comb.`、`pl.` 等词性识别；支持结构化复数、比较级、最高级及可点击的词干原型（Lemma）跳转（例如 `took` → `原型（过去式）take`）。
- 导出前过滤 XML 1.0 非法控制字符，提高超大规模词库构建稳定性。

### 安装脚本升级
- `scripts/install.sh` 支持自动中英文提示切换（及 `--lang zh|en`）、`--status` 安装状态检查、`--uninstall` 一键卸载与 1.5 GiB 磁盘空间预检。

## 升级提示

- 因 `v1.3.0` 将词典 `CFBundleIdentifier` 切换为固定无版本标识，从 `v1.2.1` 升级后请在“词典 → 设置…”中重新勾选一次“ECDICT 简明英汉字典”（同时保持至少勾选一个系统自带词典）；后续版本升级将不再需要重新勾选。
- 升级后如三指查询仍显示旧布局，请完全退出并重新打开**发起查询的应用**（如浏览器或备忘录）。

## 验证与构建说明

- 83 项自动化单元测试与 `xsltproc` XSLT 偏好变换测试全部通过，4 个 Shell 脚本全部通过 `bash -n` 与 `shellcheck` 静态检查。
- 实测上游 `ecdict.mini.csv` + 2026-10 完整补丁（`changes.csv` + `news.csv`）端到端 XML 导出与流式校验通过。
- 发布前请在 macOS 本机使用 `scripts/build_release.sh` 完成 Apple DDK 编译、ZIP/PKG 打包、SHA-256 校验与 Dictionary.app / 三指查询实机验收。
