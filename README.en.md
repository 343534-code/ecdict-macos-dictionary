# ECDICT macOS Dictionary

[简体中文](README.md) | **English**

[![CI](https://github.com/343534-code/ecdict-macos-dictionary/actions/workflows/ci.yml/badge.svg)](https://github.com/343534-code/ecdict-macos-dictionary/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/343534-code/ecdict-macos-dictionary?label=release)](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest)
[![Platform](https://img.shields.io/badge/platform-macOS-black)](#requirements)
[![License](https://img.shields.io/github/license/343534-code/ecdict-macos-dictionary)](LICENSE)

**English–Chinese lookup, built into your Mac. Around 3.4 million ECDICT entries, available offline.**

Look up English words while reading, writing, coding, or studying. ECDICT macOS Dictionary brings Chinese definitions to Apple's Dictionary.app and system Look Up, so you can check a word without opening a browser. Once installed, it works offline with no account, ads, or additional background process.

[Download latest release](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest) · [Installation](#installation) · [FAQ](#faq) · [Build from source](#build-from-source)

> [!TIP]
> 🔊 Want real human pronunciations? Check out [ECDICT 英汉发音词典](https://github.com/thisIsZs/ecdict-audio-dictionary) by [@thisIsZs](https://github.com/thisIsZs). It builds on this project and adds recorded audio, separate noun/verb pronunciations, and playback in the Look Up popup.

![Illustrated Look Up demo: compact definitions first, expanded details afterward; not a macOS screen recording](docs/images/lookup-demo-v121.gif)

> **Illustrated interface animation, not a screen recording.** This demonstrates the compact and expanded views in v1.2.1. Panel height, typography, and expansion behavior depend on macOS and the app used for lookup. See the [current layout preview](docs/lookup-preview.md) (Chinese).

> [!IMPORTANT]
> In Dictionary → Settings, enable **ECDICT 简明英汉字典** and **at least one dictionary supplied with macOS**. On some macOS versions, enabling only a third-party dictionary may prevent definitions from appearing.

## Quick start

Open Terminal and run:

```bash
curl -fsSL https://github.com/343534-code/ecdict-macos-dictionary/releases/latest/download/install.sh | /bin/bash
```

The installer downloads the latest release, checks available disk space, verifies its SHA-256 checksum, backs up any existing copy with the same name, and installs to `~/Library/Dictionaries/`. No administrator password is required. [`scripts/install.sh`](scripts/install.sh) automatically adapts to English or Chinese locales (or accepts `--lang en|zh`) and also supports `--status` and `--uninstall`.

Then open **Dictionary → Settings** (`Command-,`), enable **ECDICT 简明英汉字典** alongside a built-in dictionary, and search for `two`.

Prefer a manual installation? Download the release ZIP, extract it, and copy the entire `ECDICT 简明英汉字典.dictionary` bundle to `~/Library/Dictionaries/`. Create that folder if needed, then enable the dictionary as above.

## About the dictionary

This project converts [skywind3000/ECDICT](https://github.com/skywind3000/ECDICT) data (supporting upstream CSV builds with the October 2026 community translation updates, plus legacy 1.0.28 MDX compatibility) into Apple's native `.dictionary` format, with layouts designed for both Dictionary.app and the compact Look Up panel.

In v1.3.0, Look Up initially shows the first original definition for each part of speech while native Dictionary.app preferences let you toggle phonetics, study rank badges, WordNet English definitions (off by default), clickable inflections/lemmas, exam tags, and corpus frequency ranks.

| Feature | Details |
| --- | --- |
| Data | ECDICT (~3.4 million base entries, with support for the 2026-10 upstream update adding 14,915 translations and 3,286 new entries) |
| Lookup | Dictionary.app, right-click Look Up, and three-finger tap in supported apps |
| Entry content | Headword, phonetics, parts of speech, Chinese definitions, optional English definitions, clickable inflections/lemmas, exam tags, and BNC/contemporary frequency ranks |
| Preferences | Native Dictionary.app settings toggles for IPA, ranks, English definitions, inflections, exam tags, and frequency |
| Offline use | Local dictionary data; no account, ads, usage tracking, or additional background process |
| Other formats | Upstream MDX for compatible readers such as Eudic, GoldenDict, and MDict |

The entry count includes inflected forms, phrases, proper nouns, and extended vocabulary; it does not mean 3.4 million distinct everyday words. Available fields vary by entry. This is an **English–Chinese dictionary**, intended for readers who use Chinese definitions.

### Highlights

- **Stay with your reading.** Open complete entries in Dictionary.app or use system Look Up in compatible apps. Gesture support depends on your device and settings.
- **Definitions first, details when needed.** A compact initial view keeps lookup readable; expansion reveals the rest of the entry.
- **Native Dictionary.app preferences.** Show or hide phonetics, Oxford/Collins badges, WordNet English definitions, inflections/lemma links, exam tags, and corpus frequency right inside Dictionary Settings.
- **Learning information in one place.** Display available pronunciation, Oxford/Collins markers, clickable inflections and lemma links, exam tags, and accurately ordered BNC / contemporary corpus ranks from the source data.
- **Use it offline.** After downloading and installing, lookups need no network connection or separate background app.
- **Inspect the source.** CSV/MDX conversion scripts, CSS, XSLT preference rules, build configuration, and data attribution are included.

### Screenshots

The following screenshots show **v1.2.0**, not the latest v1.3.0 view. See the [layout preview](docs/lookup-preview.md) (Chinese) for the newer design.

| ECDICT | Dictionary supplied with macOS |
| --- | --- |
| ![Actual v1.2.0 Dictionary.app lookup for take](docs/images/dictionary-app-take-v120.jpg) | ![Actual lookup for take in a dictionary supplied with macOS](docs/images/apple-dictionary-take.jpg) |

Both screenshots were captured in Dictionary.app on the same Mac; neither is a generated interface.

### Understanding the labels

- `Oxford 3000`: membership in the Oxford 3000 core vocabulary, as recorded in the source.
- `Collins 1★–5★`: the source's Collins frequency rating; more stars generally indicate greater frequency.
- `中考`, `高考`, `CET4`, and similar tags: Chinese exam vocabulary labels recorded by ECDICT.
- `BNC #60` / `当代语料 #80`: ranks in the British National Corpus (`bnc`) and ECDICT's contemporary corpus (`frq`); lower numbers indicate more frequent words.

Labels reflect the upstream data, rather than a new assessment or a guarantee of current exam coverage.

### In development: semantic restructuring

A separate, reviewable layer is being developed to organize selected entries by English word sense and add short English explanations and at most one example sentence per entry, without overwriting the original ECDICT data. **The current release uses the original-data rendering; the full dictionary has not been rewritten with AI.** See the [semantic architecture](docs/semantic-architecture.md) (Chinese) for scope and quality gates.

## Requirements

- macOS 10.11 or later is the build target; not every historical version has been tested.
- The installed dictionary occupies about **424 MiB**. Allow at least **1.5 GB** for downloading, extraction, and backups.
- ZIP and command-line installation are per user and require no administrator password. PKG installation is system-wide and requires one.
- Internet access is needed to download the files, but not to look up words afterward.

## Downloads

Get these files from [Releases](https://github.com/343534-code/ecdict-macos-dictionary/releases/latest):

| File | Purpose |
| --- | --- |
| `ECDICT-macOS-Dictionary-v<version>.zip` | Recommended per-user installation; no administrator password |
| `ECDICT-macOS-Dictionary-v<version>.pkg` | System-wide graphical installer; unsigned and not notarized |
| `ECDICT-MDX-1.0.28.mdx` | Upstream MDX for compatible dictionary readers |
| `install.sh` | Open-source installer (`--status`, `--uninstall`, `--lang en\|zh`) |
| `SHA256SUMS.txt` | SHA-256 checksums for release assets |

To check a manual download, obtain `SHA256SUMS.txt` from the **same release** and run this in the download folder:

```bash
shasum -a 256 -c SHA256SUMS.txt
```

If you downloaded only some assets, missing-file warnings for the others are expected. Check that each file you did download reports `OK`.

## Installation

### Option 1: command-line installer

Use the command in [Quick start](#quick-start). After installation, enable ECDICT and a built-in dictionary in Dictionary settings.

If a system-wide copy already exists in `/Library/Dictionaries/`, the installer stops to avoid installing a user-level copy that macOS may ignore. Update that installation using the latest PKG instead.

### Option 2: ZIP with Finder

1. Download and extract the release ZIP.
2. Quit Dictionary completely with `Command-Q`.
3. In Finder, choose **Go → Go to Folder…** and enter `~/Library/`.
4. Open or create the `Dictionaries` folder.
5. Copy the entire `ECDICT 简明英汉字典.dictionary` bundle into it, **not just its `Contents` folder**.
6. Reopen Dictionary and choose **Dictionary → Settings** (Preferences on older macOS versions).
7. Enable **ECDICT 简明英汉字典** and **at least one built-in dictionary**. Drag ECDICT toward the top to prioritize it.
8. Quit and reopen Dictionary, then search for `two`.

If you previously installed experimental ECDICT builds with `优化版`, `高对比版`, or `结构化版` in their names, disable those entries and move their old bundles out of the dictionary folder before using the release build.

### Option 3: PKG installer

1. Download the release PKG and open it.
2. Follow the installer prompts and enter an administrator password when asked.
3. The dictionary is installed to `/Library/Dictionaries/` for users of this Mac.
4. Enable ECDICT and at least one built-in dictionary in Dictionary settings.

> [!WARNING]
> The PKG is unsigned and not notarized. If macOS blocks it, verify that it came from this repository's release and that its checksum matches, then use **System Settings → Privacy & Security → Open Anyway** if you choose to proceed. The ZIP and command-line methods are alternatives.

### Enable three-finger Look Up

In **System Settings → Trackpad → Point & Click**, enable **Look up & data detectors** and select **Tap with Three Fingers**, where available. Try a word in Safari, Notes, TextEdit, or another app supporting system Look Up. Right-click **Look Up** is another entry point.

The available gesture and menu labels vary by macOS version and device. If ECDICT is absent, enable it in Dictionary settings, move it higher in the list, close the lookup panel, and try again.

### Use the MDX in another reader

Download `ECDICT-MDX-1.0.28.mdx`, import it through your reader's dictionary-management interface, and enable it. Eudic, GoldenDict, and MDict use different menu names; follow your reader's import instructions. The macOS-specific layout shown above belongs to the `.dictionary` build.

## Update or uninstall

**To update**, use the same installation method as before: rerun the installer for a user-level copy, or use the latest PKG for a system-wide copy. Quit and reopen Dictionary. When upgrading from v1.2.1 to v1.3.0, re-enable ECDICT once in Dictionary Settings (v1.3.0 switches to a stable versionless `CFBundleIdentifier` so future updates preserve your selection and preferences). Look up `release` and expand “More” to verify the definitions, inflections, exam tags, and frequency ranks, or customize display toggles under Dictionary Settings.

If Look Up still shows an old layout, save your work and fully quit and reopen the **app initiating the lookup**, such as your browser. Restarting Dictionary alone may not refresh an index held by another app. Sign out and back in if needed. Keep only one release copy across `/Library/Dictionaries/` and `~/Library/Dictionaries/`, as macOS may prioritize the system-wide copy.

**To uninstall**, run `bash scripts/install.sh --uninstall` for a user-level copy, or disable ECDICT in Dictionary settings, quit Dictionary, and move its `.dictionary` bundle to the Trash from the installation folder. A system-wide installation may require an administrator password to remove. Reopen Dictionary afterward.

## FAQ

### The dictionary is missing after installation

Check that the complete `.dictionary` bundle is in the correct folder, quit and reopen Dictionary, and look near the bottom of its settings list. Enable the entry manually. If necessary, sign out of macOS and back in.

### ECDICT appears, but definitions do not

Enable **at least one dictionary supplied with macOS** alongside ECDICT, then fully quit and reopen Dictionary. This addresses a compatibility issue on some macOS versions; it does not mean ECDICT needs internet access. Also check for old experimental copies.

### Why does Look Up look different from Dictionary.app?

macOS can filter or override third-party dictionary CSS in its lookup panel. Colors, dimensions, and expansion behavior may vary by system version, appearance mode, and host app. Dictionary.app displays the full layout.

### Why is the download large?

The dictionary contains about 3.4 million source entries and their offline content. The extracted bundle occupies around 424 MiB (approximate baseline, varying slightly by dataset revision).

## Build from source

### Option A: Build from upstream CSV + 2026-10 patches (recommended, no LZO required)

CSV export uses only the Python 3 standard library—no `readmdict` or `python-lzo` compilation is needed:

```bash
# 1. Fetch upstream data (stardict 3.4M archive or ecdict 760k CSV) + 2026-10 patches
python3 scripts/fetch_ecdict_data.py --dataset stardict --include-patches --extract

# 2. Export XML, build with Apple DDK, and package ZIP / PKG / SHA256SUMS.txt
./scripts/build_release.sh \
  --source-csv data/ecdict/stardict.csv \
  --patch-changes data/ecdict/changes.csv \
  --patch-news data/ecdict/news.csv
```

You can override the Apple Dictionary Development Kit path without editing the `Makefile`:

```bash
DICT_BUILD_TOOL_DIR="/path/to/Dictionary Development Kit" ./scripts/build_release.sh ...
```

### Option B: Build from legacy ECDICT 1.0.28 MDX

To build from the legacy MDX archive, install LZO and the pinned Python dependencies:

```bash
brew install lzo
python3 -m pip install -r requirements.txt
./scripts/build_release.sh --source-mdx "简明英汉字典增强版.mdx"
```

You can also run `scripts/export_ecdict_styled.py` and `make -C dictionary-source all` separately. A full build takes time and several GB of temporary disk space. Apple's development tools are not included; build compatibility depends on your macOS and kit versions.

## Running tests locally

Running the test suite does not require LZO or Apple's Dictionary Development Kit. Install `requirements-semantic.txt` (and optionally `xsltproc` to exercise real XSLT preference transformations) and run `unittest`:

```bash
python3 -m pip install -r requirements-semantic.txt
python3 -m unittest discover -s tests -v
```

To run the full set of checks executed by GitHub Actions CI:

```bash
python3 -m compileall -q scripts semantic_cleanup tests
python3 -c "import plistlib, xml.etree.ElementTree as ET; [ET.parse(p) for p in ('dictionary-source/MyInfo.plist', 'dictionary-source/MyDictionary.xsl', 'dictionary-source/MyDictionary_prefs.html')]; assert plistlib.load(open('dictionary-source/MyInfo.plist', 'rb')).get('CFBundleShortVersionString')"
bash -n scripts/install.sh scripts/build_pkg.sh scripts/build_release.sh packaging/scripts/postinstall
shellcheck scripts/install.sh scripts/build_pkg.sh scripts/build_release.sh packaging/scripts/postinstall
```

See [CONTRIBUTING.md](CONTRIBUTING.md) (Chinese) for contribution guidelines.

## Repository layout

```text
.github/                      GitHub Actions CI workflow and issue templates
README.md                     Chinese introduction and guide
README.en.md                  English introduction and guide
CHANGELOG.md                  Summary of changes across releases
CONTRIBUTING.md               Contribution and local verification guide
dictionary-source/            Styles, XSLT preference rules, prefs UI, Info.plist, and Makefile
packaging/                    PKG installer scripts (postinstall)
scripts/                      CSV/MDX loaders & exporter, data fetcher, installer, and release scripts
semantic_cleanup/             Semantic restructuring contracts and validation
docs/                         Layout previews, architecture docs, and release notes (docs/releases/)
tests/                        Unit tests, CSV/patch export tests, XSLT preference tests, and schema tests
requirements.txt              Pinned Python dependencies for legacy MDX builds (not required for CSV)
requirements-semantic.txt     Python dependencies for tests and semantic validation
LICENSE                       MIT license text retained from ECDICT
NOTICE                        Data attribution and unofficial-project notice
```

## Attribution and license

Dictionary data comes from [skywind3000/ECDICT](https://github.com/skywind3000/ECDICT) (including 1.0.28 and community updates). This repository retains its MIT license notice, `Copyright (c) 2017 Linwei`. The legacy MDX description also refers to “MIT / CC” without identifying a specific Creative Commons variant; this distribution relies on the retained MIT text. Conversion scripts and formatting changes are provided under the same [MIT License](LICENSE). See [NOTICE](NOTICE).

This is an unofficial conversion, with no affiliation with or endorsement by Apple Inc. or the ECDICT maintainers. The content is provided as-is under its license; accuracy and suitability for specialist use are not guaranteed.
