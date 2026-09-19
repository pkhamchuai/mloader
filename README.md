# Mangaplus Downloader

[![Latest Github release](https://img.shields.io/github/tag/hurlenko/mloader.svg)](https://github.com/hurlenko/mloader/releases/latest)
![Python](https://img.shields.io/badge/python-v3.6+-blue.svg)
![License](https://img.shields.io/badge/license-GPLv3-blue.svg)

## **mloader** - download manga from mangaplus.shueisha.co.jp

## 🚩 Table of Contents

- [Installation](#-installation)
- [Usage](#-usage)
- [Command line interface](#%EF%B8%8F-command-line-interface)

## 💾 Installation

The recommended installation method is using `pip`:

```bash
pip install mloader
```

After installation, the `mloader` command will be available. Check the [command line](%EF%B8%8F-command-line-interface) section for supported commands.

## 📙 Usage

Copy the url of the chapter or title you want to download and pass it to `mloader`.

You can use `--title` and `--chapter` command line argument to download by title and chapter id.

You can download individual chapters or full title (but only available chapters).

Chapters can be saved as `CBZ` archives (default) or separate images by passing the `--raw` parameter.

## 🖥️ Command line interface

Currently `mloader` supports these commands

```
Usage: mloader [OPTIONS] [URLS]...

  Command-line tool to download manga from mangaplus

Options:
  --version                       Show the version and exit.
  -o, --out <directory>           Save directory (not a file)  [default:
                                  mloader_downloads]
  -r, --raw                       Save raw images  [default: False]
  -q, --quality [super_high|high|low]
                                  Image quality  [default: super_high]
  -s, --split                     Split combined images  [default: False]
  -c, --chapter INTEGER           Chapter id
  -t, --title INTEGER             Title id
  -b, --begin INTEGER RANGE       Minimal chapter to try to download
                                  [default: 0;x>=0]
  -e, --end INTEGER RANGE         Maximal chapter to try to download  [x>=1]
  -l, --last                      Download only the last chapter for title
                                  [default: False]
  --chapter-title                 Include chapter titles in filenames
                                  [default: False]
  --chapter-subdir                Save raw images in sub directory by chapter
                                  [default: False]
  --help                          Show this message and exit.
```

## MangaPlus integration API

Pass a token file explicitly when embedding `mloader`; its contents are sent as
the MangaPlus session token and are never logged. Keep the token file outside
version control (the default `token.txt` is ignored).

```python
from functools import partial
from mloader.exporter import CBZExporter
from mloader.loader import MangaLoader

loader = MangaLoader(
    partial(CBZExporter, destination="downloads"),
    token_file="/secure/path/mangaplus-token.txt",
)
chapters = loader.list_chapters(100020)
# Or: from mloader import list_chapters; list_chapters(100020, token_file="/secure/path/mangaplus-token.txt")
# Each item includes chapter_id, name (including special names), title_id,
# language, and viewer_url.
results = loader.download(title_ids=[100020], min_chapter=0, max_chapter=9999)
# Each result has title_id, chapter_id, output_path, and error.
```

For automation, list available chapters without log output:

```bash
mloader --token-file /secure/path/mangaplus-token.txt --list-chapters --title 100020
```

The command prints one JSON array to standard output. Download failures exit
nonzero and do not print `SUCCESS`. CBZ downloads are written to `.cbz.part`,
verified, and atomically renamed only after completion.
