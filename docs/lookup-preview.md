# 最新查询页面 · v2.0.0

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="images/v2-hero-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="images/v2-hero-light.png">
  <img alt="ECDICT v2.0.0 完整词条深浅色排版效果（macOS 原生 WebKit 渲染）" src="images/v2-hero-light.png" width="840">
</picture>

![v2.0.0 查询浮窗排版示意动画（macOS 原生 WebKit 渲染，非系统录屏）](images/v2-lookup-demo.gif)

以上图片与动图均由本机 macOS 原生 WebKit（`WKWebView`）加载 `v2.0.0` 生产 `MyDictionary.css` 与 `MyDictionary.xsl` 渲染生成，**其中浮窗动图为排版与交互层次示意动画（非系统实机录屏）**。系统实际浮窗尺寸、毛玻璃外观和“更多”位置可能因 macOS 版本与发起查询的应用而略有差异。

## 视觉与排版亮点

- **Apple 原生精装辞书风**：采用纯黑白灰四级明暗层级（无硬编码页面背景，浅/深色与三指查询毛玻璃面板自动校调对比度），搭配 `ui-serif` 500 Medium 衬线词头、纯牛津竖线 `| ... |` + SF `ss07` 国际音标、`halt` 紧凑降噪中文全角分号与 Style C 静默底栏标签。
- **语义嵌套词性归组**：按词性整洁分组展示全部原始释义（多词性标注 `A. / B.`，单词性省略 `A.`；多义项使用 `① ②`，单义项省略 `①`），无词性领域补充行仅在紧跟词性分节后以虚线与“领域补充”轻隔。
- **三指查询紧凑模式**：在系统快速查询浮窗中自动切换弹性词性列宽，隐藏 `A./B.` 与中文词性注释，并支持通过偏好中的「紧凑」密度进一步收紧，兼顾首屏信息密度与可读性。

## 原生偏好设置（`version=4`）

在「词典 → 设置…」（`Command-,`）中选中“ECDICT 简明英汉字典”，可实时自定义以下 9 项设置：

- **排版风格**：全衬线辞书风（`Songti SC` 宋体正文，默认） / 现代无衬线正文（`PingFang SC`）；
- **排版密度**：标准（默认） / 紧凑（完整窗口与三指查询浮窗均生效）；
- **国际音标**：显示 IPA（默认） / 隐藏音标；
- **释义与详情**：次要「网络」释义（仅含网络释义的词条始终保留）、词汇评级（Oxford 3000 / Collins 星级）、WordNet 原文英文释义（默认关闭）、词形变化与原型跳转、考试大纲标签、语料库词频排名（`BNC` / `当代语料`）。底栏全部关闭时自动隐藏底栏与分割线。

## 多词条交互式 HTML 布局预览

下方 HTML 预览页直接由生产渲染器与生产 `MyDictionary.css` 生成，涵盖 `release`、`take`、`alphabetical, alphabetic`、`welcome`、`pro bono`、`absolutization`、`ace`、`took`、`cardstock`、`blockchain`、`GitHub` 与前言页共 12 组样本，并内置顶部控制条以切换视图、排版风格、排版密度与开关状态：

[深色布局预览](layout-preview-vnext.html) · [浅色布局预览](layout-preview-light-vnext.html) · [查看 Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases)

GitHub 文件浏览器仅显示 HTML 源码；下载后用浏览器打开即可交互预览。浏览器样本仅用于排版检视，并非 macOS 系统查询服务本身。
