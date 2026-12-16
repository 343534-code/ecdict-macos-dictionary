<div align="center">

# ECDICT macOS Dictionary

**Native offline English–Chinese lookup built into macOS: ~3.4 million ECDICT entries with Oxford-inspired typography in Dictionary.app and system Look Up.**

[简体中文](README.md) | **English**

[![CI](https://github.com/343534-code/ecdict-macos-dictionary/actions/workflows/ci.yml/badge.svg)](https://github.com/343534-code/ecdict-macos-dictionary/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/343534-code/ecdict-macos-dictionary?label=release)](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest)
[![Platform](https://img.shields.io/badge/platform-macOS-black)](#at-a-glance)
[![License](https://img.shields.io/github/license/343534-code/ecdict-macos-dictionary)](LICENSE)

[Quick Start](#quick-start) · [Previews](#previews) · [Preferences](#preferences) · [Advanced & Build](#advanced--build)

<br />

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/v2-hero-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/images/v2-hero-light.png">
  <img alt="ECDICT macOS Dictionary v2.0.0 full-entry layout rendered with macOS native WebKit (light and dark mode)" src="docs/images/v2-hero-light.png" width="880">
</picture>

</div>

---

## Quick Start

Open Terminal and run this one-line installer (installs to `~/Library/Dictionaries/` for the current user—**no administrator password required**):

```bash
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash
```

The installer fetches the latest release, checks 1.5 GiB free disk space, verifies SHA-256 checksums, backs up any previous copy, and refreshes Dictionary services. You can inspect [`scripts/install.sh`](scripts/install.sh) before running.

> [!IMPORTANT]
> After installation, open **Dictionary → Settings…** (`Command-,`), enable **ECDICT 简明英汉字典**, and **keep at least one dictionary supplied with macOS enabled**. On some macOS versions, enabling only a third-party dictionary prevents definitions from appearing. Drag ECDICT toward the top to prioritize it.

Common maintenance commands:

```bash
# Check local installation paths, version, and compare against the latest GitHub release
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash -s -- --status

# Install a specific release tag (e.g. v2.0.0)
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash -s -- --version v2.0.0

# Uninstall the per-user copy
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash -s -- --uninstall
```

<details>
<summary>Other installation options (manual ZIP / system-wide PKG / Terminal / three-finger Look Up / MDX readers)</summary>

### Manual ZIP via Finder (no administrator password)

1. Download `ECDICT-macOS-Dictionary-v<version>.zip` from [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) and extract it to get `ECDICT 简明英汉字典.dictionary`.
2. Quit Dictionary completely (`Command-Q`).
3. In Finder, choose **Go → Go to Folder…**, enter `~/Library/`, and open or create the `Dictionaries` folder.
4. Copy the entire `ECDICT 简明英汉字典.dictionary` bundle into it (**not just its `Contents` folder**).
5. Reopen **Dictionary → Settings…**, enable ECDICT alongside at least one built-in dictionary, then search for `release` or `take`.

### Graphical PKG installer (system-wide, administrator password required)

1. Download `ECDICT-macOS-Dictionary-v<version>.pkg` from [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) and open it.
2. Follow the prompts to install into `/Library/Dictionaries/` for all users on this Mac, then enable ECDICT in Dictionary Settings.
3. **Security note**: The PKG is unsigned and not notarized. If macOS blocks it, verify its checksum against the release `SHA256SUMS.txt` first, then allow it via **System Settings → Privacy & Security → Open Anyway**. Prefer the one-line installer or ZIP if you want to avoid unsigned installers.

### Manual Terminal install from an extracted ZIP

```bash
mkdir -p "$HOME/Library/Dictionaries"
ditto "ECDICT 简明英汉字典.dictionary" \
  "$HOME/Library/Dictionaries/ECDICT 简明英汉字典.dictionary"
killall -9 LookupViewService com.apple.DictionaryServiceHelper 2>/dev/null || true
killall Dictionary 2>/dev/null || true
```

### Enable three-finger Look Up

In **System Settings → Trackpad → Point & Click**, enable **Look up & data detectors** and select **Tap with Three Fingers** (where available). Hover over any English word in Safari, Notes, Preview, or another compatible app and three-finger tap, or right-click and choose **Look Up**.

### Use the MDX in Eudic, GoldenDict, or MDict

Download `ECDICT-MDX-1.0.28.mdx` from [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) and import it through your reader's dictionary management screen. The v2.0 layout and native preferences apply specifically to the macOS `.dictionary` bundle.

### Removing legacy experimental builds

If you previously installed early test bundles containing `优化版`, `高对比版`, or `结构化版` in their names, uncheck them in Dictionary Settings, quit Dictionary, and remove those old folders from `~/Library/Dictionaries/`.

</details>

---

## Previews

`v2.0.0` redesigns the dictionary after Apple's built-in Oxford English–Chinese dictionary: a calibrated 4-level monochrome grayscale hierarchy, `ui-serif` 500 Medium headwords, pure Oxford vertical-bar `| ... |` IPA with SF `ss07` phonetics, default `Songti SC` serif glosses (with a modern sans-serif option), OpenType `halt`-tightened Chinese semicolons, and understated metadata key tags.

### Three-finger Look Up

Inside the system Look Up popover, entries automatically switch to a compact layout with an elastic part-of-speech column so long POS labels never collide with definitions—showing concise meanings upfront and expanding smoothly when you click **More** (illustrated UI animation rendered with macOS native WebKit and production CSS, not a system screen recording):

<div align="center">
  <img alt="v2.0.0 Look Up layout animation rendered with macOS native WebKit and production CSS (not a system screen recording)" src="docs/images/v2-lookup-demo.gif" width="720">
</div>

> Want to inspect all 11 stress-test entries across light/dark themes, full-window, and 375px Look Up layouts in a browser? See the [v2.0.0 layout preview page](docs/lookup-preview.md) (Chinese).

### Side-by-side comparison

Left: `take` rendered with macOS native WebKit (`WKWebView`) using production `v2.0.0` `MyDictionary.css` and `MyDictionary.xsl`. Right: actual Dictionary.app capture of the macOS built-in English–Chinese dictionary for `take`:

| ECDICT macOS Dictionary v2.0.0 (native WebKit render) | Dictionary supplied with macOS (Dictionary.app capture) |
| :---: | :---: |
| ![ECDICT v2.0.0 lookup for take rendered with macOS native WebKit](docs/images/v2-compare-ecdict.png) | ![Actual Dictionary.app capture for take in macOS built-in dictionary](docs/images/v2-compare-apple.png) |

**Understanding the footer index**:

- **`Oxford 3000`**: membership in the Oxford 3000 core vocabulary, as recorded in ECDICT;
- **`Collins 1★–5★`**: Collins frequency star rating from the upstream dataset (more stars indicate higher frequency);
- **`大纲` (Exam tags)**: Chinese exam vocabulary labels recorded by ECDICT (`中考`, `高考`, `CET4`, `CET6`, `考研`, `TOEFL`, `IELTS`, `GRE`);
- **`BNC` / `当代语料` (Contemporary corpus)**: frequency ranks in the British National Corpus (`bnc`) and ECDICT's contemporary corpus (`frq`)—lower numbers indicate more frequent words. Labels faithfully mirror upstream data without fabricating tags or mislabeling `frq` as COCA.

---

## Preferences

Select **ECDICT 简明英汉字典** in **Dictionary → Settings…** (`Command-,`) to customize typography, density, and metadata live via XSLT 1.0 (`version=4`). When all footer toggles are disabled, the entire footer and divider line are omitted cleanly:

<div align="center">
  <img alt="macOS native WebKit rendering of the v2.0.0 Dictionary Settings panel (MyDictionary_prefs.html)" src="docs/images/v2-prefs.png" width="660">
</div>

| Section | Preference | Default | Behavior |
| --- | --- | --- | --- |
| **Appearance & Typography** | **Typography** (`typography`) | Full Serif | Switch between **Full Serif Book Style (`Songti SC` Chinese gloss)** and **Modern Sans (`PingFang SC`)** |
| **Appearance & Typography** | **Density** (`density`) | Standard | Switch between **Standard** and **Compact**—effective in both Dictionary.app and three-finger Look Up |
| **Pronunciation** | **IPA Phonetics** (`pronunciation`) | Show IPA | Pure Oxford vertical-bar format with SF `ss07` IPA; toggleable, with no fabricated BrE/AmE labels on multi-variant entries |
| **Definitions & Details** | **Secondary `[网络]` senses** (`web`) | On | Hide supplementary web glosses when standard dictionary definitions exist; **entries with only `[网络]` glosses are always preserved** |
| **Definitions & Details** | **Vocabulary ranks** (`ranks`) | On | Toggle `Oxford 3000` and `Collins 1★–5★` in the footer index row |
| **Definitions & Details** | **English definitions** (`endef`) | Off | Toggle upstream WordNet English definitions (CSV builds only; shorthand WordNet POS labels are normalized automatically) |
| **Definitions & Details** | **Inflections & lemma links** (`inflections`) | On | Toggle the lemma jump banner on inflected entries and clickable inflection links in the footer |
| **Definitions & Details** | **Exam outline tags** (`exams`) | On | Toggle exam outline tags (`中考`, `高考`, `CET4`, `CET6`, `考研`, `TOEFL`, `IELTS`, `GRE`) |
| **Definitions & Details** | **Corpus frequency ranks** (`frequency`) | On | Toggle `BNC` and `当代语料` (`frq`) ranks; toggling either side of the index row leaves no stray dots |

### At a Glance

| Dimension | Details |
| --- | --- |
| **Data & scale** | Built from [skywind3000/ECDICT](https://github.com/skywind3000/ECDICT) `stardict.csv` (~3.4M base entries including inflections, phrases, and proper nouns) plus the 2026-10 community update (14,915 completed translations + 3,286 new entries), while preserving 1.0.28 MDX build compatibility |
| **Parsing fidelity** | Recognizes high-frequency `un.`, `na.`, `suff.`, `ph.`, and `vbl.` POS markers with optional Chinese POS annotations, expands 15 subject abbreviations into soft Oxford parenthetical tags, and preserves original gloss text and ordering |
| **Entry points** | macOS `Dictionary.app`, three-finger tap Look Up, right-click **Look Up**, Spotlight, and compatible system text services |
| **Requirements & size** | Build target macOS 10.11+; unpacked `.dictionary` bundle is ~**445 MiB** (allow at least **1.5 GiB** free space for download, extraction, and backup) |
| **Privacy & open source** | 100% offline with no account, ads, telemetry, or background daemon; all export scripts, CSS, XSLT preferences, and packaging scripts are open and auditable |
| **Other readers** | Ships alongside upstream `ECDICT-MDX-1.0.28.mdx` for Eudic, GoldenDict, MDict, and compatible readers |

> This is an **English–Chinese dictionary** intended for readers who want Chinese definitions.

---

## Ecosystem & Evolution

- **Human Audio Edition**: Looking for recorded pronunciations and Look Up audio playback? Check out [ECDICT 英汉发音词典](https://github.com/thisIsZs/ecdict-audio-dictionary), maintained by [@thisIsZs](https://github.com/thisIsZs) on top of this project.
- **Semantic Restructuring Layer (In Progress)**: An independent, offline reviewable layer is being explored under `semantic_cleanup/` to organize high-value learner senses and bilingual examples without overwriting upstream ECDICT data. The `v2.0.0` release remains faithful to original-data rendering; see [docs/semantic-architecture.md](docs/semantic-architecture.md) (Chinese).

---

## Advanced & Build

<details>
<summary>Release downloads & SHA-256 verification</summary>

Download assets from [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest):

| File | Purpose |
| --- | --- |
| `ECDICT-macOS-Dictionary-v<version>.zip` | Recommended per-user installation; no administrator password |
| `ECDICT-macOS-Dictionary-v<version>.pkg` | System-wide graphical installer; unsigned and not notarized |
| `ECDICT-MDX-1.0.28.mdx` | Upstream MDX for Eudic, GoldenDict, MDict, and compatible readers |
| `install.sh` | Open-source installer (`--status`, `--version`, `--open`/`--no-open`, `--uninstall`, `--lang en\|zh`) |
| `SHA256SUMS.txt` | SHA-256 checksums for all release assets |

To verify manual downloads, save `SHA256SUMS.txt` from the **same release** and run in your download folder:

```bash
shasum -a 256 -c SHA256SUMS.txt
```

Missing-file warnings for assets you did not download are expected; verify every downloaded asset reports `OK`.

</details>

<details>
<summary>Upgrading, uninstalling & FAQ</summary>

### Upgrading cleanly

- Update with the same method you originally used: rerun the one-line command for a user-level copy, or install the latest PKG for a system-wide copy.
- Because `CFBundleIdentifier` has remained fixed (`com.ecdict.dictionary.concise-english-chinese`) since `v1.3.0`, upgrading from `v1.3.0` to `v2.0.0` keeps ECDICT enabled automatically. If upgrading from `v1.2.1` or earlier, re-enable ECDICT once in Dictionary Settings.
- If Look Up still displays an older layout, save your work and fully quit and reopen the **app initiating the lookup** (e.g., Safari or Notes). Restarting Dictionary alone may not flush another app's cached index; sign out and back in if needed.
- Keep only one copy across `/Library/Dictionaries/` and `~/Library/Dictionaries/`, as macOS may prefer the system-wide copy (`install.sh --status` detects duplicates automatically).

### Uninstalling

- **User-level copy**: Run `curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash -s -- --uninstall`, or uncheck ECDICT in Dictionary Settings, quit Dictionary, and move `~/Library/Dictionaries/ECDICT 简明英汉字典.dictionary` to the Trash.
- **System-wide (PKG) copy**: Uncheck ECDICT in Dictionary Settings, quit Dictionary, and remove `/Library/Dictionaries/ECDICT 简明英汉字典.dictionary` (administrator password required).

### FAQ

- **Dictionary does not appear after installation**: Confirm the entire `.dictionary` bundle is inside `~/Library/Dictionaries/`, fully quit (`Command-Q`) and reopen Dictionary, and scroll to the bottom of **Dictionary → Settings…** to enable it.
- **ECDICT appears, but definitions do not show**: Ensure **at least one built-in macOS dictionary** is enabled alongside ECDICT, then quit and reopen Dictionary. This is a macOS compatibility quirk, not an internet requirement.
- **ECDICT is missing in three-finger Look Up**: Look Up only queries enabled dictionaries; check ECDICT in Dictionary Settings, drag it higher in the list, close the popover, and try again.
- **Why is the dictionary ~445 MiB unpacked?**: It stores ~3.4 million full offline entries and Apple Dictionary search indices locally on disk.

</details>

<details>
<summary>Build from source & run local tests</summary>

### Option A: Build from upstream CSV + 2026-10 patches (recommended, no LZO)

CSV export uses only the Python 3 standard library—no `readmdict` or `python-lzo` compilation needed:

```bash
# 1. Fetch upstream data (stardict 3.4M archive or ecdict 760k CSV) + 2026-10 patches
python3 scripts/fetch_ecdict_data.py --dataset stardict --include-patches --extract

# 2. Export XML, validate streaming structure, build with Apple DDK, and package ZIP / PKG / SHA256SUMS.txt
./scripts/build_release.sh \
  --source-csv data/ecdict/stardict.csv \
  --patch-changes data/ecdict/changes.csv \
  --patch-news data/ecdict/news.csv
```

Override the local Apple Dictionary Development Kit path if needed:

```bash
DICT_BUILD_TOOL_DIR="/path/to/Dictionary Development Kit" ./scripts/build_release.sh ...
```

### Option B: Build from legacy ECDICT 1.0.28 MDX

```bash
brew install lzo
python3 -m pip install -r requirements.txt
./scripts/build_release.sh --source-mdx "简明英汉字典增强版.mdx"
```

> Apple no longer actively maintains the Dictionary Development Kit for general users; Apple's build tools are not included in this repository, and a full build requires several GB of temporary disk space.

### Running tests & CI checks locally

No LZO or Apple DDK is needed to run the test suite (install `xsltproc` to exercise real XSLT 1.0 preference transformations):

```bash
python3 -m pip install -r requirements-semantic.txt
python3 -m compileall -q scripts semantic_cleanup tests
python3 -c "import plistlib, xml.etree.ElementTree as ET; [ET.parse(p) for p in ('dictionary-source/MyInfo.plist', 'dictionary-source/MyDictionary.xsl', 'dictionary-source/MyDictionary_prefs.html')]; assert plistlib.load(open('dictionary-source/MyInfo.plist', 'rb')).get('CFBundleShortVersionString')"
python3 -m unittest discover -s tests -v
bash -n scripts/install.sh scripts/build_pkg.sh scripts/build_release.sh packaging/scripts/postinstall
shellcheck scripts/install.sh scripts/build_pkg.sh scripts/build_release.sh packaging/scripts/postinstall
```

See [CONTRIBUTING.md](CONTRIBUTING.md) (Chinese) and [CHANGELOG.md](CHANGELOG.md) for contribution workflow and full history.

</details>

<details>
<summary>Repository layout</summary>

```text
.github/                   GitHub Actions CI workflow and issue templates
README.md                  Chinese documentation
README.en.md               English documentation
CHANGELOG.md               Release history summary
CONTRIBUTING.md            Contribution and local verification guide
dictionary-source/         CSS, XSLT preference rules, prefs UI, Info.plist, and Makefile
packaging/                 PKG installer scripts (postinstall)
scripts/                   CSV/MDX exporter, data fetcher, preview generator, installer, and build scripts
semantic_cleanup/          Offline semantic restructuring contracts, rules, and validators
docs/                      Layout previews, real screenshots, architecture docs, and release notes (docs/releases/)
tests/                     Export, XSLT preference, installer CLI, and semantic schema unit tests
requirements.txt           Pinned Python dependencies for legacy MDX builds (not needed for CSV)
requirements-semantic.txt  Python dependencies for unit tests and semantic validation
LICENSE                    MIT license text retained from ECDICT
NOTICE                     Data attribution and unofficial-project notice
```

</details>

---

## Feedback & What's Next

The open-source edition of ECDICT macOS Dictionary will always remain **MIT-licensed, offline, and ad-free**.

- **Shape what comes next (~1 min)**: We are exploring optional add-ons—including a curated high-frequency learner pack (`.dictionary` + `.mdx`) and a lightweight native macOS companion app (global lookup, offline OCR, and Obsidian/Anki export). Share your preferences in this [short feedback survey](https://wj.qq.com/s2/29096967/mbz2/) (optionally leave your email/GitHub handle for early access to a free 500-word curated sample pack).
- **Support open-source maintenance**: If this dictionary saves you time, consider starring the repository or sharing feedback via GitHub Issues.

---

## Attribution & License

Dictionary data comes from [skywind3000/ECDICT](https://github.com/skywind3000/ECDICT) (including 1.0.28 and community updates). This repository retains its MIT license notice, `Copyright (c) 2017 Linwei` (see [LICENSE](LICENSE) and [NOTICE](NOTICE)). The legacy MDX description also refers to “MIT / CC” without specifying a Creative Commons variant; this distribution relies on the retained MIT text, and conversion scripts and styling changes are provided under the same MIT License.

This is an unofficial conversion with no affiliation with or endorsement by Apple Inc. or the ECDICT maintainers. The content is provided as-is under its license; accuracy and suitability for specialist use are not guaranteed.
