#!/usr/bin/env python3
"""Plant one mistake at a time in a made-up set of pages; surface_drift.py must name each one.

    python3 test_surface_drift.py      # no network
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "surface_drift.py"
BINARY, KIT_ZIP, OTHER = "a1" * 32, "b2" * 32, "c3" * 32
GOOD = {
    "release.json": json.dumps({"tag_name": "v4.5.6", "assets": [
        {"name": "loci-v4.5.6-macos-arm64", "digest": "sha256:" + BINARY},
        {"name": "kit.zip", "digest": "sha256:" + KIT_ZIP}]}),
    "site/download.html": f"<p>v4.5.6</p><code>{BINARY}</code><code>{KIT_ZIP}</code>",
    "site/features.html": "as of v4.5.6, was v4.4.0",
    "site/llms-full.txt": "## [v4.5.6]\n## [v4.4.0]\n",
    "docs/docs/index.md": "v4.5.6",
    "docs/docs/reference/cli.md": "as of v4.5.6",
    "docs/docs/changelog.md": "## v4.5.6\n## v4.4.0\n",
    "docs/docs/getting-started/llmage.md": "loci-v4.5.6-macos-arm64 from v4.5.6",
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
        self.assertIn("10 pages, 1 drifted, 0 unread", out)

    def test_pages_that_agree_pass(self):
        code, out = self.run_with()
        self.assertEqual(code, 0, out)
        self.assertIn("10 pages, 0 drifted, 0 unread", out)

    def test_every_page_left_at_the_old_version_is_named(self):
        for name in GOOD:
            if name != "release.json":
                with self.subTest(name):
                    where, page = name.replace("docs/docs/", "docs/").split("/", 1)
                    self.drifts(name, GOOD[name].replace("4.5.6", "4.4.0"), f"{where} {page}:", "4.4.0")

    def test_a_page_ahead_of_the_release_or_with_no_version(self):
        self.drifts("site/features.html", "as of v4.6.0", "newest version named is 4.6.0")
        self.drifts("docs/docs/index.md", "no number here", "names no version")
        self.drifts("kit/README.md", "no number here", "states no version")

    def test_the_download_page(self):
        page = "site/download.html"
        self.drifts(page, GOOD[page] + "v4.4.0", "still names 4.4.0")
        self.drifts(page, GOOD[page].replace(BINARY, ""), "binary's checksum is not on the page")
        self.drifts(page, GOOD[page].replace(KIT_ZIP, OTHER), "c3c3c3c3c3c3... belongs to no file")
        self.drifts(page, GOOD[page].replace(BINARY, BINARY[:-1] + "2"), "not on the page", "belongs to no file")

    def test_the_kit_may_run_ahead(self):
        code, out = self.run_with(files={"kit/README.md": "share one version line (4.6.0,",
                                         "kit/loci-cli/Cargo.toml": 'version = "4.6.0-rc.1"\n'})
        self.assertEqual(code, 0, out)

    def test_what_cannot_be_read_is_not_a_pass(self):
        for name, line in (("site/features.html", "UNREAD  site features.html"),
                           ("release.json", "UNREAD  latest release")):
            with self.subTest(name):
                code, out = self.run_with(files={name: None})
                self.assertEqual(code, 2, out)
                self.assertIn(line, out)


if __name__ == "__main__":
    unittest.main()
