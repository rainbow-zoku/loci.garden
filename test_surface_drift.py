#!/usr/bin/env python3
"""Plant one mistake at a time in a made-up set of pages; surface_drift.py must name each one.

    python3 test_surface_drift.py      # no network
"""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import surface_drift

TOOL = Path(__file__).resolve().parent / "surface_drift.py"
BINARY, KIT_ZIP, OTHER = "a1" * 32, "b2" * 32, "c3" * 32
GOOD = {
    "release.json": json.dumps({"tag_name": "v4.5.6", "assets": [
        {"name": "loci-other-v4.5.6-macos-arm64", "digest": "sha256:" + KIT_ZIP},
        {"name": "loci-v4.5.6-macos-arm64", "digest": "sha256:" + BINARY},
        {"name": "kit.zip", "digest": "sha256:" + KIT_ZIP}]}),
    "site/download.html": f"<p>v4.5.6</p>curl /v4.5.6/loci-v4.5.6-macos-arm64<code>{BINARY}</code><code>{KIT_ZIP}</code>",
    "site/features.html": "Every tag since v2.0.0 is signed (the newest is v4.5.6)",
    "site/llms.txt": "(loci-core 2.0 stable, 4.5.6 candidate in the kit)",
    "site/llms-full.txt": "**Kit release**: v4.5.6 (abc)\n## [v4.5.6]\n## [v4.4.0]\n",
    "docs/docs/index.md": '<meta content="VitePress v1.6.4"> v4.5.6',
    "docs/docs/reference/cli.md": "as of v4.5.6",
    "docs/docs/changelog.md": "## v4.5.6\n## v4.4.0\nThe current release is v4.5.6;",
    "docs/docs/architecture.md": "Since v2.0.0 one line. The release is v4.5.6. Current: 4.5.6, a candidate",
    "docs/docs/faq.md": "v4.5.6. The app was archived in v0.7.0-beta",
    "docs/docs/contributing.md": "CLI, v4.5.6. The log format (0.2.0)",
    "docs/docs/concepts/index.md": "v4.5.6, before v5.0.0-rc.1",
    "docs/docs/rooms/index.md": "(v4.5.6)",
    "docs/docs/extension/index.md": "(v4.5.6)",
    "docs/docs/getting-started/llmage.md": "v4.5.6\nloci --version   # loci 4.5.6 (loci format 2)",
    "docs/docs/getting-started/scholar.md": "v4.5.6",
    "kit/README.md": "share one version line (4.5.6, format 2)",
    "kit/loci-cli/Cargo.toml": '[package]\nversion = "4.5.6"\n',
}


class Drift(unittest.TestCase):
    def run_with(self, **changes):
        """Run on the good pages with some replaced (None removes one). Returns (exit code, output)."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, text in {**GOOD, **changes.get("files", {})}.items():
                if text is not None:
                    (root / name).parent.mkdir(parents=True, exist_ok=True)
                    (root / name).write_text(text, encoding="utf-8")
            r = subprocess.run([sys.executable, str(TOOL), "--release", str(root / "release.json"),
                                "--site", str(root / "site"), "--docs", str(root / "docs"),
                                "--kit", str(root / "kit")], capture_output=True, text=True)
            return r.returncode, r.stdout + r.stderr

    def drifts(self, name, text, *says):
        code, out = self.run_with(files={name: text})
        self.assertEqual(code, 1, out)
        line = next(l for l in out.splitlines() if l.startswith("DRIFT"))
        for s in says:
            self.assertIn(s, line)
        self.assertIn("17 pages, 1 drifted, 0 unread", out)

    def test_pages_that_agree_pass(self):
        code, out = self.run_with()
        self.assertEqual(code, 0, out)
        self.assertIn("17 pages, 0 drifted, 0 unread", out)

    def test_every_page_left_at_an_old_version_is_named(self):
        for name in GOOD:
            for old in ("4.4.0", "4.5.5"):
                if name != "release.json":
                    with self.subTest(name, old=old):
                        where, page = name.replace("docs/docs/", "docs/").split("/", 1)
                        text = GOOD[name].replace("4.4.0", "4.3.0").replace("4.5.6", old)
                        self.drifts(name, text, f"{where} {page}:", old)

    def test_a_history_page_that_calls_an_old_release_current(self):
        for name, old in (("docs/docs/changelog.md", "current release is v4.5.6"),
                          ("site/llms-full.txt", "**Kit release**: v4.5.6")):
            with self.subTest(name):
                self.drifts(name, GOOD[name].replace(old, old.replace("4.5.6", "4.4.0")),
                            "calls 4.4.0 the current release")

    def test_a_history_page_without_the_new_release(self):
        self.drifts("docs/docs/changelog.md", "## v4.5.5\n## v4.4.0\n", "newest version named is 4.5.5")

    def test_a_page_that_cannot_be_read_outranks_a_drifted_one(self):
        code, out = self.run_with(files={"site/llms.txt": None, "docs/docs/faq.md": "v4.4.0"})
        self.assertEqual(code, 2, out)
        self.assertIn("17 pages, 1 drifted, 1 unread", out)

    def test_the_addresses_it_reads_live(self):
        asked = []
        def get(where):
            asked.append(where)
            return GOOD["release.json"]
        with mock.patch.object(surface_drift, "get", get), mock.patch.object(sys, "argv", ["x"]), \
                contextlib.redirect_stdout(io.StringIO()):
            surface_drift.main()
        docs = [n.removeprefix("docs/docs/").removesuffix(".md").removesuffix("index")
                for n in GOOD if n.startswith("docs/")]
        self.assertEqual(sorted(asked), sorted(
            ["https://api.github.com/repos/huximaxi/loci/releases/latest"]
            + ["https://loci.garden/" + n[5:] for n in GOOD if n.startswith("site/")]
            + ["https://docs.loci.garden/" + n for n in docs]
            + ["https://raw.githubusercontent.com/huximaxi/loci/main/" + n[4:] for n in GOOD if n.startswith("kit/")]))

    def test_a_page_ahead_of_the_release_or_with_no_version(self):
        self.drifts("site/features.html", "as of v4.6.0", "names 4.6.0; does not name the release")
        self.drifts("site/llms-full.txt", "## [v4.6.0]", "newest version named is 4.6.0")
        self.drifts("docs/docs/index.md", "no number here", "names no version")
        self.drifts("kit/README.md", "no number here", "states no version")

    def test_one_stale_mention_beside_a_right_one(self):
        for name, stale in (("site/features.html", "the newest is v4.4.0"), ("docs/docs/index.md", "v4.4.0"),
                            ("docs/docs/index.md", "loci-v4.4.0-macos-arm64"),
                            ("docs/docs/getting-started/llmage.md", "# loci 4.4.0 (loci format 2)"),
                            ("docs/docs/architecture.md", "Current: 4.4.0, a candidate"),
                            ("site/llms.txt", "4.4.0 candidate")):
            with self.subTest(stale):
                self.drifts(name, f"{GOOD[name]} {stale}", "names 4.4.0")

    def test_the_version_of_vitepress_is_not_ours(self):
        for v in ("4.5.6", "4.4.0", "9.0.0"):
            self.drifts("docs/docs/index.md", f"VitePress v{v}", "names no version")
            code, out = self.run_with(files={"docs/docs/index.md": f"VitePress v{v} and v4.5.6"})
            self.assertEqual(code, 0, out)

    def test_the_download_page(self):
        page = "site/download.html"
        self.drifts(page, GOOD[page].replace("loci-v4.5.6-macos", "loci-v4.4.0-macos"), "names 4.4.0")
        self.drifts(page, GOOD[page].replace(BINARY, ""), "binary's checksum is not on the page")
        self.drifts(page, GOOD[page].replace(KIT_ZIP, OTHER), "c3c3c3c3c3c3... belongs to no file")
        self.drifts(page, GOOD[page].replace(BINARY, BINARY[:-1] + "2"), "not on the page", "belongs to no file")

    def test_the_kit_may_run_ahead(self):
        code, out = self.run_with(files={"kit/README.md": "share one version line (4.6.0,",
                                         "kit/loci-cli/Cargo.toml": 'version = "4.6.0-rc.1"\n'})
        self.assertEqual(code, 0, out)

    def test_a_release_that_is_not_a_plain_version_is_said_plainly(self):
        code, out = self.run_with(files={"release.json": GOOD["release.json"].replace("v4.5.6\"", "v5.0.0-rc.1\"", 1)})
        self.assertEqual(code, 2, out)
        self.assertIn("v5.0.0-rc.1 is not a plain vX.Y.Z release", out)

    def test_what_cannot_be_read_is_not_a_pass(self):
        for name, line in (("site/features.html", "UNREAD  site features.html"),
                           ("release.json", "UNREAD  latest release")):
            with self.subTest(name):
                code, out = self.run_with(files={name: None})
                self.assertEqual(code, 2, out)
                self.assertIn(line, out)


if __name__ == "__main__":
    unittest.main()
