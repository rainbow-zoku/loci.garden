#!/usr/bin/env python3
"""Do the public loci pages agree with the latest release of the kit?

    python3 surface_drift.py                 # the live pages
    python3 surface_drift.py --site .        # this checkout instead of the live site
    python3 surface_drift.py --docs ../loci-docs

Truth is the kit's latest GitHub release: its version and the checksums of its files.
Public reads only, no login, writes nothing. Run it by hand after a release or a deploy.
It checks version numbers on the pages listed below, not every page, and checksums only on
download.html. It cannot judge wording, and it skips alpha, beta and rc versions. A page that
names a full version newer than the release, even as a plan, is reported.

Exit 0: all agree. 1: something drifted. 2: something could not be read.
Tests: python3 test_surface_drift.py
"""
import argparse
import json
import re
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RELEASE = "https://api.github.com/repos/huximaxi/loci/releases/latest"
REPO = "https://raw.githubusercontent.com/huximaxi/loci/main/"
SITE = ["download.html", "features.html", "llms.txt", "llms-full.txt"]
DOCS = {
    "index.md": "",
    "reference/cli.md": "reference/cli",
    "changelog.md": "changelog",
    "architecture.md": "architecture",
    "faq.md": "faq",
    "contributing.md": "contributing",
    "concepts/index.md": "concepts/",
    "rooms/index.md": "rooms/",
    "extension/index.md": "extension/",
    "getting-started/llmage.md": "getting-started/llmage",
    "getting-started/scholar.md": "getting-started/scholar",
}
# main may run ahead of the release, never behind it: file, and where it states its version
KIT = {
    "README.md": re.compile(r"share one version line \((\d+)\.(\d+)\.(\d+)"),
    "loci-cli/Cargo.toml": re.compile(r'^version = "(\d+)\.(\d+)\.(\d+)', re.M),
}
# These two list old releases on purpose: only their newest version counts, and any sentence
# that says which release is the current one.
HISTORY = {"llms-full.txt", "changelog.md"}
NUM = r"(\d+)\.(\d+)\.(\d+)(?!\w|\.\d|-(?:alpha|beta|rc))"
# v1.2.3 anywhere (also inside loci-v1.2.3-macos-arm64), but not "since v1.2.3", which is history
VTAG = re.compile(r"(?<![\w.])(?<!since )(?<!Since )v" + NUM)
# the same without the v, where a page states the current version that way
BARE = re.compile(r"(?:\bloci |\bCurrent: )" + NUM + r"|(?<![\w.])(\d+)\.(\d+)\.(\d+)(?= candidate)")
CURRENT = re.compile(r"(?:current release is|\*\*Kit release\*\*:) \**v?" + NUM)
# VitePress writes its own version into every docs page
VITEPRESS = re.compile(r"VitePress v\d+\.\d+\.\d+")
SHA = re.compile(r"(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])")


def get(where):
    if isinstance(where, Path):
        return where.read_text(encoding="utf-8")
    req = urllib.request.Request(where, headers={"User-Agent": "surface-drift", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8")


def show(v):
    return ".".join(map(str, v))


def read_release(text):
    """The released version, the checksum of the macOS binary, and every checksum."""
    rel = json.loads(text)
    tag = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", rel["tag_name"])
    if not tag:
        raise ValueError(f"{rel['tag_name']} is not a plain vX.Y.Z release")
    want = tuple(map(int, tag.groups()))
    sums = {a["name"]: a["digest"].removeprefix("sha256:") for a in rel["assets"]}
    binary = sums[f"loci-{rel['tag_name']}-macos-arm64"]
    return want, binary, set(sums.values())


def judge(name, text, want, binary, sums):
    """Every way one page disagrees with the release; an empty list means it agrees."""
    if name in KIT:
        m = KIT[name].search(text)
        got = tuple(map(int, m.groups())) if m else None
        if got and got >= want:
            return []
        return [f"version is {show(got)}, older than the release" if got else "states no version"]
    text = VITEPRESS.sub("", text)
    found = {tuple(int(n) for n in m if n) for m in VTAG.findall(text) + BARE.findall(text)}
    out = []
    if not found:
        out.append("names no version")
    elif name in HISTORY:
        if max(found) != want:
            out.append(f"newest version named is {show(max(found))}")
        said = {tuple(map(int, m)) for m in CURRENT.findall(text)}
        out += [f"calls {show(v)} the current release" for v in sorted(said - {want})]
    else:
        off = sorted(found - {want})
        if off:
            out.append(f"names {', '.join(map(show, off))}")
        if want not in found:
            out.append("does not name the release")
    if name == "download.html":
        on_page = set(SHA.findall(text))
        if binary not in on_page:
            out.append("the released binary's checksum is not on the page")
        out += [f"checksum {h[:12]}... belongs to no file in this release" for h in sorted(on_page - sums)]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--site", type=Path, help="a loci.garden checkout, instead of the live site")
    ap.add_argument("--docs", type=Path, help="a loci-docs checkout, instead of the live docs")
    ap.add_argument("--kit", type=Path, help="a loci checkout, instead of its main branch on GitHub")
    ap.add_argument("--release", type=Path, help="a saved copy of the release JSON (for the tests)")
    a = ap.parse_args()
    try:
        want, binary, sums = read_release(get(a.release or RELEASE))
    except Exception as e:
        print(f"UNREAD  latest release: {e!r}")
        return 2
    print(f"release {show(want)}, binary {binary[:12]}...")
    pages = [("site", n, a.site / n if a.site else f"https://loci.garden/{n}") for n in SITE]
    pages += [("docs", n, a.docs / "docs" / n if a.docs else f"https://docs.loci.garden/{u}") for n, u in DOCS.items()]
    pages += [("kit", n, a.kit / n if a.kit else REPO + n) for n in KIT]

    def one(page):
        try:
            return judge(page[1], get(page[2]), want, binary, sums), None
        except Exception as e:
            return [], e

    drifted = unread = 0
    with ThreadPoolExecutor(8) as ex:
        for (where, name, _), (bad, err) in zip(pages, ex.map(one, pages)):
            if err:
                unread += 1
                print(f"UNREAD  {where} {name}: {err!r}")
            elif bad:
                drifted += 1
                print(f"DRIFT   {where} {name}: " + "; ".join(bad))
            else:
                print(f"ok      {where} {name}")
    print(f"{len(pages)} pages, {drifted} drifted, {unread} unread")
    return 2 if unread else 1 if drifted else 0


if __name__ == "__main__":
    sys.exit(main())
