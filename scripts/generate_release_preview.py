"""Generate v2.0 multi-entry interactive previews and demo page from the production renderer."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.ecdict_data import DictRecord
from scripts.export_ecdict_styled import (
    read_bundle_version,
    render_front_matter_body,
    render_record,
)

# All sample records below are 100% verbatim from upstream data/ecdict/stardict.csv.
SAMPLE_RELEASE = DictRecord(
    word="release",
    phonetic="ri'li:s",
    translation=(
        "n. 释放, 发泄, 豁免, 发行, 释放证书\n"
        "vt. 释放, 解除, 放松, 豁免, 免除, 发布, 放弃, 让与\n"
        "n. 发布\n"
        "[计] 版本, 发布"
    ),
    definition=(
        "n. merchandise issued for sale or public showing (especially a record or film)\n"
        "n. a process that liberates or discharges something\n"
        "n. a device that when pressed will release part of a mechanism\n"
        "n. activity that frees or expresses creative energy or emotion"
    ),
    collins=5,
    oxford=True,
    exam_tags=("考研", "CET4", "CET6", "TOEFL", "IELTS", "GRE"),
    bnc=1232,
    frq=1120,
    exchange="d:released/i:releasing/p:released/s:releases/3:releases",
)

SAMPLE_TAKE = DictRecord(
    word="take",
    phonetic="teik",
    translation=(
        "vt. 拿, 取, 抓, 带领, 获得, 就座, 接受, 吃, 吸引, 采取, 乘, 需要, 花费\n"
        "vi. 吃掉对方棋子, 抓住, 起作用, 依法获得财产\n"
        "n. 拿, 取, 收成, 奏效"
    ),
    definition=(
        "n. the act of photographing a scene or part of a scene without interruption\n"
        "v. carry out\n"
        "v. require (time or space)\n"
        "v. get into one's hands, take physically"
    ),
    collins=1,
    oxford=True,
    exam_tags=("中考", "高考", "IELTS"),
    bnc=51,
    frq=63,
    exchange="p:took/d:taken/i:taking/3:takes/s:takes",
)

SAMPLE_ALPHABETICAL = DictRecord(
    word="alphabetical, alphabetic",
    phonetic=",ælfə'betikəl; ,ælfə'betik",
    translation="adj. 字母(表)的；用字母(表示)的；按字母顺序",
)

SAMPLE_WELCOME = DictRecord(
    word="welcome",
    phonetic="'welkәm",
    translation=(
        "n. 欢迎, 欢迎词\n"
        "a. 受欢迎的, 可随意的, 可喜的\n"
        "vt. 欢迎, 接待\n"
        "interj. 欢迎"
    ),
    definition=(
        "n. the state of being welcome\n"
        "n. a greeting or reception\n"
        "v. accept gladly\n"
        "v. bid welcome to; greet upon arrival"
    ),
    collins=4,
    oxford=True,
    exam_tags=("中考", "高考"),
    bnc=1647,
    frq=1545,
    exchange="d:welcomed/p:welcomed/3:welcomes/i:welcoming/s:welcomes",
)

SAMPLE_PRO_BONO = DictRecord(
    word="pro bono",
    translation="[法] 为了利益, 慈善的",
)

SAMPLE_ABSOLUTIZATION = DictRecord(
    word="absolutization",
    translation="n. 绝对化",
)

SAMPLE_ACE = DictRecord(
    word="ace",
    phonetic="eis",
    translation=(
        "n. 幺点, 好手, 少许, 发球得分\n"
        "a. 一流的, 杰出的\n"
        "[计] 应答允许, 自适应计算机试验, 自动呼叫设备, 自动执行控制"
    ),
    definition=(
        "n. one of four playing cards in a deck having a single pip on its face\n"
        "n. someone who is dazzlingly skilled in any field\n"
        "n. a serve that the receiver is unable to reach\n"
        "v. score an ace against"
    ),
    collins=2,
    bnc=4892,
    frq=13343,
    exchange="s:aces/i:acing/p:aced/3:aces/d:aced",
)

SAMPLE_TOOK = DictRecord(
    word="took",
    phonetic="tuk",
    translation="take的过去式",
    definition=(
        "v carry out\n"
        "v require (time or space)\n"
        "v take somebody somewhere"
    ),
    exchange="0:take/1:p",
)

SAMPLE_CARDSTOCK = DictRecord(
    word="cardstock",
    phonetic="kɑ:d stɔk",
    translation="un. 卡片材料\n[网络] 卡片纸；标准卡片；卡纸",
)

SAMPLE_BLOCKCHAIN = DictRecord(
    word="blockchain",
    phonetic="blɒkt'ʃeɪn",
    translation="na. (脚踏车等的)车链\n[网络] 块环链；数据块链；资料块链",
)

SAMPLE_GITHUB = DictRecord(
    word="GitHub",
    translation="[网络] 源码托管；开源项目；控制工具",
)


def _inline_production_css() -> str:
    raw = (ROOT / "dictionary-source" / "MyDictionary.css").read_text(encoding="utf-8")
    lines = [
        line
        for line in raw.splitlines()
        if not line.strip().startswith("@charset")
    ]
    return "\n".join(lines)


def _build_cases(version: str) -> list[dict[str, object]]:
    return [
        {
            "id": "release",
            "group": "release",
            "title": "1. release — 标准多义 + 同词性归组 + 领域补充 + 完整元数据",
            "note": "核查：纯牛津竖线音标 | rɪˈliːs |、语义嵌套词性归组（n. ①②）、紧缩分号 ；、.pos-section + .loose-section 虚线区隔、底栏与索引单边开关",
            "html": render_record(SAMPLE_RELEASE),
            "popover": True,
        },
        {
            "id": "take",
            "group": "take",
            "title": "2. take — 超长 13 义项 + 3 词性压力测试",
            "note": "核查：长串分号扫读节奏、多行自然折行、窄浮窗首屏露出度与多词性纵线对齐",
            "html": render_record(SAMPLE_TAKE),
            "popover": True,
        },
        {
            "id": "alphabetical",
            "group": "alphabetical",
            "title": "3. alphabetical, alphabetic — 24 字符长词头 + 双音标变体",
            "note": "核查：长词头与双变体音标 | ˌælfəˈbetɪkəl; ˌælfəˈbetɪk | 折行不拆散竖线、单词性省略 A.、不臆造英/美标注",
            "html": render_record(SAMPLE_ALPHABETICAL),
            "popover": True,
        },
        {
            "id": "welcome",
            "group": "welcome",
            "title": "4. welcome — 长词性 interj. 与短词性混排回归验证",
            "note": "核查：窄浮窗 minmax(32px, max-content)——n. / a. / vt. 保持 32px 齐整，interj. 自动撑开绝不撞字",
            "html": render_record(SAMPLE_WELCOME),
            "popover": True,
        },
        {
            "id": "pro-bono",
            "group": "pro-bono",
            "title": "5. pro bono — 纯无词性领域词条（[法]）回归验证",
            "note": "核查：无前置 .pos-section 时，绝不画孤立虚线、绝不显示“领域补充”小标题，自然左对齐展示",
            "html": render_record(SAMPLE_PRO_BONO),
            "popover": True,
        },
        {
            "id": "absolutization",
            "group": "absolutization",
            "title": "6. absolutization — 极简无元数据长尾词",
            "note": "核查：无音标、无英文释义、无底栏元数据，底部干干净净无多余空白与孤立分割线",
            "html": render_record(SAMPLE_ABSOLUTIZATION),
            "popover": True,
        },
        {
            "id": "ace",
            "group": "long-domain",
            "title": "7. ace — 长领域释义折行验证（[计] 超单行长度）",
            "note": "核查：.loose-item { display: block; } + .domain-tag { margin-right: 6px; }，375px 窄浮窗下长中文释义紧跟 (计算机) 自然流式折行，不孤立标签",
            "html": render_record(SAMPLE_ACE),
            "popover": True,
        },
        {
            "id": "took",
            "group": "special",
            "title": "8a. took — 变形词原型快捷条（.lemma-banner）",
            "note": "核查：词头下方轻灰展示 → 原型 take · 过去式，可点击跳转且受「词形」开关控制，无冗余空底栏",
            "html": render_record(SAMPLE_TOOK),
            "popover": True,
        },
        {
            "id": "cardstock",
            "group": "special",
            "title": "8b. cardstock — 新增高频词性 un. + 次要 [网络] 释义",
            "note": "核查：un. 识别为「不可数名词」；关闭顶部「次要 [网络]」开关后，整块 .loose-section 与虚线同步消失",
            "html": render_record(SAMPLE_CARDSTOCK),
            "popover": True,
        },
        {
            "id": "blockchain",
            "group": "special",
            "title": "8c. blockchain — 新增高频词性 na. + 次要 [网络] 释义",
            "note": "核查：na. 识别为「名词 / 形容词」；次要 [网络] 可随开关隐藏",
            "html": render_record(SAMPLE_BLOCKCHAIN),
            "popover": True,
        },
        {
            "id": "github",
            "group": "special",
            "title": "8d. GitHub — 仅有 [网络] 释义保护（.sense-web-only）",
            "note": "核查：关闭顶部「次要 [网络]」开关时依然完整保留，确保不出现空白词条，且无前置词性不画虚线",
            "html": render_record(SAMPLE_GITHUB),
            "popover": True,
        },
        {
            "id": "front-matter",
            "group": "front-matter",
            "title": "9. front_back_matter — 内置前言页精装排版",
            "note": "核查：关于页在亮/暗色、标准/紧凑、无衬线/全衬线模式下的牛津黑白灰层级与阅读舒适度",
            "html": render_front_matter_body(version, "CSV + 2026-10 社区修订补丁"),
            "popover": False,
        },
    ]


def _render_preview_page(default_theme: str, version: str, prod_css: str) -> str:
    cases = _build_cases(version)
    cases_json = json.dumps(cases, ensure_ascii=False).replace("</", "<\\/")
    theme_label = "暗色 Dark" if default_theme == "dark" else "亮色 Light"
    dark_active = ' class="active"' if default_theme == "dark" else ""
    light_active = ' class="active"' if default_theme == "light" else ""

    return f"""<!doctype html>
<html lang="zh-CN"
  data-preview-theme="{default_theme}"
  data-body-font="serif"
  data-density="standard"
  data-view="dual"
  data-word="all"
  data-en="off"
  data-web="on"
  data-pr="on"
  data-infl="on"
  data-exams="on"
  data-ranks="on"
  data-freq="on">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ECDICT v{version} · {theme_label} 多词条排版预览</title>
<style id="production-css">
{prod_css}
</style>
<style id="preview-shell-css">
  /* =====================================================================
     Preview Shell Only (NOT part of production MyDictionary.css)
     Explicitly simulates Light/Dark tokens so both preview files render
     accurately regardless of the viewer's macOS system appearance.
     ===================================================================== */
  html[data-preview-theme="dark"] {{
    color-scheme: dark;
    --fg-primary: rgb(224, 224, 224);
    --fg-secondary: rgb(154, 154, 154);
    --fg-tertiary: rgb(104, 104, 104);
    --fg-rule: rgb(61, 61, 61);
    --fg-dot: rgb(88, 88, 88);
    --tag-bg: rgba(255, 255, 255, 0.11);
    --tag-fg: rgba(255, 255, 255, 0.72);

    --shell-bg: #111113;
    --shell-bar: rgba(28, 28, 30, 0.92);
    --shell-border: rgba(255, 255, 255, 0.10);
    --shell-text: #d1d1d6;
    --shell-muted: #8e8e93;
    --shell-chip-bg: rgba(255, 255, 255, 0.06);
    --shell-active-bg: rgba(255, 255, 255, 0.16);
    --shell-active-text: #ffffff;

    --win-bg: rgb(26, 26, 26);
    --win-border: rgba(255, 255, 255, 0.10);
    --win-shadow: 0 18px 48px rgba(0, 0, 0, 0.50);
    --win-bar: #232325;
    --win-bar-border: rgba(255, 255, 255, 0.08);
    --popover-bg: rgba(34, 34, 36, 0.98);
    --popover-border: rgba(255, 255, 255, 0.14);
    --popover-shadow: 0 20px 52px rgba(0, 0, 0, 0.62);
  }}

  html[data-preview-theme="light"] {{
    color-scheme: light;
    --fg-primary: rgb(18, 18, 18);
    --fg-secondary: rgb(102, 102, 102);
    --fg-tertiary: rgb(152, 152, 152);
    --fg-rule: rgb(222, 222, 222);
    --fg-dot: rgb(204, 204, 204);
    --tag-bg: rgba(0, 0, 0, 0.065);
    --tag-fg: rgb(78, 78, 78);

    --shell-bg: #ededf0;
    --shell-bar: rgba(255, 255, 255, 0.92);
    --shell-border: rgba(0, 0, 0, 0.09);
    --shell-text: #3a3a3c;
    --shell-muted: #6e6e73;
    --shell-chip-bg: rgba(0, 0, 0, 0.04);
    --shell-active-bg: rgba(0, 0, 0, 0.10);
    --shell-active-text: #111113;

    --win-bg: #ffffff;
    --win-border: rgba(0, 0, 0, 0.10);
    --win-shadow: 0 14px 36px rgba(0, 0, 0, 0.08);
    --win-bar: #f6f6f8;
    --win-bar-border: rgba(0, 0, 0, 0.07);
    --popover-bg: #ffffff;
    --popover-border: rgba(0, 0, 0, 0.12);
    --popover-shadow: 0 18px 44px rgba(0, 0, 0, 0.14);
  }}

  * {{ box-sizing: border-box; }}

  body {{
    margin: 0;
    min-height: 100vh;
    background: var(--shell-bg);
    color: var(--shell-text);
    font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", sans-serif;
    padding: 0 20px 64px;
  }}

  .toolbar-wrap {{
    position: sticky;
    top: 0;
    z-index: 20;
    margin: 0 -20px 20px;
    padding: 10px 20px;
    background: var(--shell-bar);
    -webkit-backdrop-filter: blur(14px);
    backdrop-filter: blur(14px);
    border-bottom: 1px solid var(--shell-border);
  }}

  .toolbar {{
    max-width: 1140px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 7px;
  }}

  .toolbar-row {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 8px;
    font-size: 12px;
  }}

  .ctrl-group {{
    display: inline-flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 2px;
    padding: 3px;
    border-radius: 8px;
    background: var(--shell-chip-bg);
    border: 1px solid var(--shell-border);
  }}

  .ctrl-label {{
    font-size: 11px;
    color: var(--shell-muted);
    padding: 0 5px 0 4px;
    user-select: none;
  }}

  .toolbar button {{
    appearance: none;
    border: 0;
    background: transparent;
    color: var(--shell-muted);
    padding: 4px 8px;
    border-radius: 6px;
    font: inherit;
    cursor: pointer;
    transition: background 0.14s ease, color 0.14s ease;
    white-space: nowrap;
  }}

  .toolbar button:hover {{
    color: var(--shell-active-text);
    background: var(--shell-chip-bg);
  }}

  .toolbar button.active,
  .toolbar button.toggle-on {{
    background: var(--shell-active-bg);
    color: var(--shell-active-text);
    font-weight: 500;
  }}

  .page {{
    max-width: 1140px;
    margin: 0 auto;
    display: flex;
    flex-direction: column;
    gap: 28px;
  }}

  .spec-banner {{
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 8px 16px;
    padding: 10px 14px;
    border-radius: 10px;
    border: 1px solid var(--shell-border);
    background: var(--shell-chip-bg);
    font-size: 12px;
    color: var(--shell-muted);
    line-height: 1.55;
  }}

  .spec-banner strong {{
    color: var(--shell-active-text);
    font-weight: 600;
  }}

  .spec-banner a {{
    color: var(--shell-active-text);
    text-decoration: underline;
    text-underline-offset: 2px;
  }}

  .swatches {{
    display: inline-flex;
    flex-wrap: wrap;
    gap: 10px;
    font-family: "SFMono-Regular", ui-monospace, Menlo, monospace;
    font-size: 11px;
  }}

  .swatch {{
    display: inline-flex;
    align-items: center;
    gap: 5px;
  }}

  .swatch i {{
    width: 10px;
    height: 10px;
    border-radius: 2px;
    border: 1px solid rgba(128, 128, 128, 0.35);
    display: inline-block;
  }}

  .case-section {{
    display: flex;
    flex-direction: column;
    gap: 12px;
  }}

  .case-section.is-hidden {{
    display: none;
  }}

  .case-header {{
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 4px 14px;
    padding: 0 2px;
  }}

  .case-title {{
    margin: 0;
    font-size: 13.5px;
    font-weight: 600;
    color: var(--shell-active-text);
  }}

  .case-note {{
    font-size: 12px;
    color: var(--shell-muted);
  }}

  .view-grid {{
    display: grid;
    grid-template-columns: minmax(0, 1fr) 375px;
    gap: 20px;
    align-items: start;
  }}

  .view-grid.single-pane {{
    grid-template-columns: minmax(0, 740px);
  }}

  html[data-view="app"] .view-grid {{
    grid-template-columns: minmax(0, 700px);
  }}

  html[data-view="app"] .pane-popover {{
    display: none;
  }}

  html[data-view="popover"] .view-grid:not(.single-pane) {{
    grid-template-columns: 375px;
  }}

  html[data-view="popover"] .view-grid:not(.single-pane) .pane-app {{
    display: none;
  }}

  .font-compare-grid {{
    display: none;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 20px;
    align-items: start;
  }}

  html[data-body-font="compare"] .view-grid {{
    display: none;
  }}

  html[data-body-font="compare"] .font-compare-grid {{
    display: grid;
  }}

  html[data-body-font="compare"][data-view="popover"] .font-compare-grid {{
    grid-template-columns: repeat(2, minmax(0, 375px));
  }}

  .compare-popover-card {{
    display: none;
  }}

  html[data-body-font="compare"][data-view="popover"] .compare-app-card {{
    display: none;
  }}

  html[data-body-font="compare"][data-view="popover"] .compare-popover-card {{
    display: block;
  }}

  @media (max-width: 980px) {{
    .view-grid,
    .font-compare-grid {{
      grid-template-columns: minmax(0, 1fr);
    }}
    .pane-popover .popover-frame {{
      max-width: 375px;
    }}
  }}

  .pane-caption {{
    font-size: 11.5px;
    color: var(--shell-muted);
    margin: 0 0 7px 2px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }}

  .pane-caption code {{
    font-family: "SFMono-Regular", ui-monospace, Menlo, monospace;
    font-size: 11px;
    color: var(--shell-muted);
  }}

  .app-frame {{
    background: var(--win-bg);
    border: 1px solid var(--win-border);
    border-radius: 12px;
    box-shadow: var(--win-shadow);
    overflow: hidden;
  }}

  .app-bar {{
    height: 30px;
    background: var(--win-bar);
    border-bottom: 1px solid var(--win-bar-border);
    padding: 0 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11.5px;
    color: var(--shell-muted);
    user-select: none;
  }}

  .traffic {{
    display: flex;
    gap: 6px;
  }}

  .traffic span {{
    width: 10px;
    height: 10px;
    border-radius: 50%;
    background: rgba(142, 142, 147, 0.30);
  }}

  .popover-frame {{
    width: 100%;
    max-width: 375px;
    background: var(--popover-bg);
    border: 1px solid var(--popover-border);
    border-radius: 14px;
    box-shadow: var(--popover-shadow);
    overflow: hidden;
  }}

  .popover-bar {{
    padding: 8px 14px 6px;
    border-bottom: 1px solid var(--win-bar-border);
    display: flex;
    align-items: center;
    justify-content: space-between;
    font-size: 11px;
    color: var(--shell-muted);
    user-select: none;
  }}

  .popover-brand {{
    font-weight: 600;
    color: var(--shell-text);
  }}

  /* Preview-only XSLT preference simulation */
  html[data-en="off"] .en-block {{ display: none; }}
  html[data-pr="off"] .pronunciation {{ display: none; }}
  html[data-web="off"] .sense-web-secondary {{ display: none; }}
  html[data-infl="off"] .lemma-banner,
  html[data-infl="off"] .footer-row-inflections {{ display: none; }}
  html[data-exams="off"] .footer-row-exams {{ display: none; }}
  html[data-ranks="off"] .index-ranks {{ display: none; }}
  html[data-freq="off"] .index-frequency {{ display: none; }}
  .pref-omitted {{ display: none !important; }}
</style>
</head>
<body>

<div class="toolbar-wrap">
  <div class="toolbar">
    <div class="toolbar-row">
      <div class="ctrl-group" role="group" aria-label="外观主题">
        <span class="ctrl-label">主题</span>
        <button type="button" data-action="theme" data-val="dark"{dark_active}>暗色 Dark</button>
        <button type="button" data-action="theme" data-val="light"{light_active}>亮色 Light</button>
      </div>

      <div class="ctrl-group" role="group" aria-label="排版风格">
        <span class="ctrl-label">风格</span>
        <button type="button" data-action="font" data-val="serif" class="active">全衬线辞书风 (Songti SC)</button>
        <button type="button" data-action="font" data-val="sans">现代无衬线 (PingFang SC)</button>
        <button type="button" data-action="font" data-val="compare">并排对比</button>
      </div>

      <div class="ctrl-group" role="group" aria-label="排版密度">
        <span class="ctrl-label">密度</span>
        <button type="button" data-action="density" data-val="standard" class="active">标准</button>
        <button type="button" data-action="density" data-val="compact">紧凑</button>
      </div>

      <div class="ctrl-group" role="group" aria-label="窗口形态">
        <span class="ctrl-label">视图</span>
        <button type="button" data-action="view" data-val="dual" class="active">完整 + 375px 双视图</button>
        <button type="button" data-action="view" data-val="app">仅完整窗口</button>
        <button type="button" data-action="view" data-val="popover">仅窄浮窗</button>
      </div>
    </div>

    <div class="toolbar-row">
      <div class="ctrl-group" role="group" aria-label="偏好开关模拟">
        <span class="ctrl-label">偏好</span>
        <button type="button" data-toggle="en">英文释义：关</button>
        <button type="button" data-toggle="web" class="toggle-on">次要 [网络]：开</button>
        <button type="button" data-toggle="pr" class="toggle-on">音标：开</button>
        <button type="button" data-toggle="infl" class="toggle-on">词形：开</button>
        <button type="button" data-toggle="exams" class="toggle-on">大纲：开</button>
        <button type="button" data-toggle="ranks" class="toggle-on">评级：开</button>
        <button type="button" data-toggle="freq" class="toggle-on">词频：开</button>
      </div>
    </div>

    <div class="toolbar-row">
      <div class="ctrl-group" role="group" aria-label="词条场景筛选">
        <span class="ctrl-label">样本</span>
        <button type="button" data-action="word" data-val="all" class="active">全部 9 类</button>
        <button type="button" data-action="word" data-val="release">1. release</button>
        <button type="button" data-action="word" data-val="take">2. take</button>
        <button type="button" data-action="word" data-val="alphabetical">3. alphabetical</button>
        <button type="button" data-action="word" data-val="welcome">4. welcome</button>
        <button type="button" data-action="word" data-val="pro-bono">5. pro bono</button>
        <button type="button" data-action="word" data-val="absolutization">6. absolutization</button>
        <button type="button" data-action="word" data-val="long-domain">7. ace (长领域)</button>
        <button type="button" data-action="word" data-val="special">8. 原型 / un. / na. / 网络</button>
        <button type="button" data-action="word" data-val="front-matter">9. 前言页</button>
      </div>
    </div>
  </div>
</div>

<main class="page">
  <div class="spec-banner">
    <div>
      <strong>ECDICT v{version} · Apple 原生牛津黑白灰精装风多词条预览</strong>（由生产渲染器 <code>render_record</code> + 生产 <code>MyDictionary.css</code> 生成，100% 使用 <code>stardict.csv</code> 原数据；非系统实机录屏。<a href="lookup-preview.md">说明</a>）
    </div>
    <div class="swatches" id="swatches">
      <span class="swatch"><i style="background:var(--fg-primary)"></i>Primary</span>
      <span class="swatch"><i style="background:var(--fg-secondary)"></i>Secondary</span>
      <span class="swatch"><i style="background:var(--fg-tertiary)"></i>Tertiary</span>
      <span class="swatch"><i style="background:var(--fg-rule)"></i>Rule</span>
    </div>
  </div>

  <div id="cases-root"></div>
</main>

<script>
  const CASES = {cases_json};

  function withClasses(html, extraClasses) {{
    return html.replace('class="entry-root', 'class="entry-root ' + extraClasses);
  }}

  function renderCases() {{
    const root = document.getElementById("cases-root");
    root.innerHTML = CASES.map(c => {{
      const popoverPane = c.popover ? `
          <div class="pane-popover">
            <p class="pane-caption"><span>三指轻点窄浮窗（375px）</span><code>.apple_client-panel</code></p>
            <div class="popover-frame apple_client-panel">
              <div class="popover-bar">
                <span class="popover-brand">ECDICT 简明英汉字典</span>
                <span>Look Up 375px</span>
              </div>
              ${{c.html}}
            </div>
          </div>` : "";

      const comparePopoverSans = c.popover ? `
            <div class="popover-frame apple_client-panel compare-popover-card">
              <div class="popover-bar">
                <span class="popover-brand">PingFang SC · 窄浮窗</span>
                <span>Look Up 375px</span>
              </div>
              ${{withClasses(c.html, "entry-style-editorial-sans")}}
            </div>` : "";

      const comparePopoverSerif = c.popover ? `
            <div class="popover-frame apple_client-panel compare-popover-card">
              <div class="popover-bar">
                <span class="popover-brand">Songti SC · 窄浮窗</span>
                <span>Look Up 375px</span>
              </div>
              ${{withClasses(c.html, "entry-style-editorial-serif")}}
            </div>` : "";

      return `
      <section class="case-section" data-case="${{c.id}}" data-group="${{c.group}}">
        <div class="case-header">
          <h2 class="case-title">${{c.title}}</h2>
          <span class="case-note">${{c.note}}</span>
        </div>

        <div class="view-grid${{c.popover ? "" : " single-pane"}}">
          <div class="pane-app">
            <p class="pane-caption"><span>词典 App 完整窗口</span><code>Dictionary.app</code></p>
            <div class="app-frame">
              <div class="app-bar">
                <div class="traffic"><span></span><span></span><span></span></div>
                <span>ECDICT 简明英汉字典</span>
                <span style="width:42px"></span>
              </div>
              ${{c.html}}
            </div>
          </div>
          ${{popoverPane}}
        </div>

        <div class="font-compare-grid">
          <div>
            <p class="pane-caption"><span>默认推荐：全衬线辞书风</span><code>ui-serif / Songti SC 600</code></p>
            <div class="app-frame compare-app-card">
              <div class="app-bar">
                <div class="traffic"><span></span><span></span><span></span></div>
                <span>Songti SC · 宋体正文</span>
                <span style="width:42px"></span>
              </div>
              ${{withClasses(c.html, "entry-style-editorial-serif")}}
            </div>
            ${{comparePopoverSerif}}
          </div>

          <div>
            <p class="pane-caption"><span>可选偏好：现代无衬线</span><code>Georgia + PingFang SC 500</code></p>
            <div class="app-frame compare-app-card">
              <div class="app-bar">
                <div class="traffic"><span></span><span></span><span></span></div>
                <span>PingFang SC · 无衬线正文</span>
                <span style="width:42px"></span>
              </div>
              ${{withClasses(c.html, "entry-style-editorial-sans")}}
            </div>
            ${{comparePopoverSans}}
          </div>
        </div>
      </section>`;
    }}).join("");
  }}

  function syncSimulatedXslt() {{
    const html = document.documentElement;
    const font = html.dataset.bodyFont;
    const density = html.dataset.density;
    const showWeb = html.dataset.web === "on";
    const showInfl = html.dataset.infl === "on";
    const showExams = html.dataset.exams === "on";
    const showRanks = html.dataset.ranks === "on";
    const showFreq = html.dataset.freq === "on";

    // Sync typography & density classes on non-compare entry-root nodes
    document.querySelectorAll(".view-grid .entry-root").forEach(el => {{
      el.classList.toggle("entry-style-editorial-serif", font === "serif");
      el.classList.toggle("entry-style-editorial-sans", font !== "serif");
    }});
    document.querySelectorAll(".entry-root").forEach(el => {{
      el.classList.toggle("entry-density-compact", density === "compact");
      el.classList.toggle("entry-density-standard", density !== "compact");
    }});

    // Mirror XSLT empty .loose-section protection
    document.querySelectorAll(".loose-section").forEach(sec => {{
      const items = Array.from(sec.querySelectorAll("li"));
      const hasVisible = items.some(li =>
        !li.classList.contains("sense-web-secondary") || showWeb
      );
      sec.classList.toggle("pref-omitted", !hasVisible);
    }});

    // Mirror XSLT index join-dot & empty footer protection
    document.querySelectorAll(".footer-row-index").forEach(row => {{
      const hasRanks = showRanks && Boolean(row.querySelector(".index-ranks"));
      const hasFreq = showFreq && Boolean(row.querySelector(".index-frequency"));
      row.querySelectorAll(".index-join").forEach(dot => {{
        dot.classList.toggle("pref-omitted", !(hasRanks && hasFreq));
      }});
      row.classList.toggle("pref-omitted", !(hasRanks || hasFreq));
    }});

    document.querySelectorAll(".entry-footer").forEach(footer => {{
      const rows = Array.from(footer.children);
      const hasVisibleRow = rows.some(row => {{
        if (row.classList.contains("footer-row-inflections")) return showInfl;
        if (row.classList.contains("footer-row-exams")) return showExams;
        if (row.classList.contains("footer-row-index")) return !row.classList.contains("pref-omitted");
        return true;
      }});
      footer.classList.toggle("pref-omitted", !hasVisibleRow);
    }});

    // Sync word category filter
    const activeWord = html.dataset.word;
    document.querySelectorAll(".case-section").forEach(sec => {{
      sec.classList.toggle("is-hidden", activeWord !== "all" && sec.dataset.group !== activeWord);
    }});
  }}

  renderCases();
  syncSimulatedXslt();

  const TOGGLE_LABELS = {{
    en: "英文释义",
    web: "次要 [网络]",
    pr: "音标",
    infl: "词形",
    exams: "大纲",
    ranks: "评级",
    freq: "词频",
  }};

  document.querySelectorAll(".toolbar button").forEach(btn => {{
    btn.addEventListener("click", () => {{
      const html = document.documentElement;
      const toggleKey = btn.dataset.toggle;
      if (toggleKey) {{
        const next = html.dataset[toggleKey] === "on" ? "off" : "on";
        html.dataset[toggleKey] = next;
        btn.classList.toggle("toggle-on", next === "on");
        btn.textContent = `${{TOGGLE_LABELS[toggleKey]}}：${{next === "on" ? "开" : "关"}}`;
        syncSimulatedXslt();
        return;
      }}

      const action = btn.dataset.action;
      const val = btn.dataset.val;
      if (action === "theme") html.dataset.previewTheme = val;
      if (action === "font") html.dataset.bodyFont = val;
      if (action === "density") html.dataset.density = val;
      if (action === "view") html.dataset.view = val;
      if (action === "word") html.dataset.word = val;

      document.querySelectorAll(`[data-action="${{action}}"]`).forEach(b => {{
        b.classList.toggle("active", b === btn);
      }});
      syncSimulatedXslt();
    }});
  }});
</script>
</body>
</html>
"""


def _render_demo_page(version: str, prod_css: str) -> str:
    body = render_record(SAMPLE_RELEASE)
    return (
        """<!doctype html><html lang="zh-CN" class="apple_client-panel"><head><meta charset="utf-8">
<title>ECDICT v"""
        + version
        + """ · 三指查询示意动画</title>
<script src="https://cdn.jsdelivr.net/npm/gsap@3.14.2/dist/gsap.min.js"></script><style>
"""
        + prod_css
        + """
:root {
  --fg-primary: rgba(255, 255, 255, 0.86);
  --fg-secondary: rgba(255, 255, 255, 0.62);
  --fg-tertiary: rgba(255, 255, 255, 0.44);
  --fg-rule: rgba(255, 255, 255, 0.20);
  --fg-dot: rgba(255, 255, 255, 0.34);
  --tag-bg: rgba(255, 255, 255, 0.11);
  --tag-fg: rgba(255, 255, 255, 0.72);
}
*{box-sizing:border-box}
html,body{width:960px;height:800px;margin:0;padding:0!important;background:#111113;color:#d1d1d6;overflow:hidden}
#root{width:960px;height:800px}
.scene-content{width:100%;height:100%;padding:30px 44px;display:flex;flex-direction:column;gap:16px}
.caption{font:20px -apple-system,'PingFang SC',sans-serif;color:#8e8e93;margin:0}
.caption strong{color:#ffffff}
.panel{padding:20px 26px 24px;border:1px solid rgba(255,255,255,0.14);border-radius:20px;background:rgba(34,34,36,0.98);overflow:hidden}
.brand{font:600 18px -apple-system,'PingFang SC',sans-serif;margin:0 0 12px;padding-bottom:10px;border-bottom:1px solid rgba(255,255,255,0.08);color:#d1d1d6}
.apple_client-panel .entry-root{padding:6px 4px;font-size:19px;line-height:1.48}
.apple_client-panel .headword{font-size:32px}
.apple_client-panel .pronunciation{font-size:20px}
.apple_client-panel .pos-section{grid-template-columns:minmax(48px,max-content) minmax(0,1fr);column-gap:10px}
.apple_client-panel .pos-heading{font-size:19px}
.apple_client-panel .sense-item{grid-template-columns:24px minmax(0,1fr);column-gap:4px}
.apple_client-panel .sense-num{font-size:18px}
.apple_client-panel .gloss{font-size:20px}
.apple_client-panel .domain-tag{font-size:18px;margin-right:8px}
.apple_client-panel .en-block{display:none}
.apple_client-panel .entry-footer{font-size:16px;margin-top:14px;padding-top:10px;gap:4px}
.apple_client-panel .footer-row{grid-template-columns:38px minmax(0,1fr)}
.more{font:500 18px -apple-system,'PingFang SC',sans-serif;color:#9a9a9a;margin:0 0 0 auto}
.footer{font:16px -apple-system,'PingFang SC',sans-serif;color:#8e8e93;margin:0}
</style></head><body><div id="root" data-composition-id="main" data-start="0" data-duration="9" data-width="960" data-height="800">
<div class="scene-content"><p class="caption"><strong>三指查询 Demo</strong> · v"""
        + version
        + """ 牛津黑白灰排版示意（非系统实机录屏）</p>
<div class="panel"><p class="brand">ECDICT 简明英汉字典</p>"""
        + body
        + """</div>
<p class="more">点击「更多」展开领域补充与索引底栏 ↓</p><p class="footer">首屏看释义 · 展开看领域补充、词形、考试大纲与词频索引</p></div></div>
<script>window.__timelines=window.__timelines||{};const tl=gsap.timeline({paused:true});
tl.from('.caption',{opacity:0,x:-8,duration:.4,ease:'power2.out'},.1)
.from('.panel',{opacity:0,scale:.985,duration:.55,ease:'power3.out'},.2)
.from('.brand',{opacity:0,duration:.3,ease:'sine.out'},.3)
.from('.entry-header',{opacity:0,y:5,duration:.35,ease:'power2.out'},.4)
.from('.pos-section',{opacity:0,duration:.3,stagger:.12,ease:'sine.out'},.55)
.from('.more',{opacity:0,duration:.35,ease:'power3.out'},1.0)
.from('.footer',{opacity:0,duration:.5,ease:'sine.out'},.5)
.from('.loose-section,.entry-footer',{opacity:0,y:6,duration:.5,stagger:.1,ease:'power3.out'},3.8)
.to('.more',{opacity:0,duration:.25,ease:'power2.in'},3.6);
window.__timelines.main=tl;</script></body></html>"""
    )


def main() -> None:
    version = read_bundle_version()
    prod_css = _inline_production_css()

    for theme, filename in (
        ("dark", "layout-preview-vnext.html"),
        ("light", "layout-preview-light-vnext.html"),
    ):
        html = _render_preview_page(theme, version, prod_css)
        (ROOT / "docs" / filename).write_text(html, encoding="utf-8")

    demo_html = _render_demo_page(version, prod_css)
    (ROOT / "docs" / "demo" / "index.html").write_text(demo_html, encoding="utf-8")


if __name__ == "__main__":
    main()
