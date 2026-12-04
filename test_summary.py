"""Run with: python -m unittest"""
import tempfile
import unittest
from pathlib import Path

import summary


class SummaryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name)
        self.write("index.md", "# Home\n")

    def write(self, path, text, encoding="utf-8"):
        file = self.src / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding)

    def summary(self):
        summary.main(self.src)
        return (self.src / "SUMMARY.md").read_text("utf-8")

    def fail_message(self):
        with self.assertRaises(SystemExit) as stopped:
            summary.main(self.src)
        return str(stopped.exception)

    def test_index_first_then_by_file_name_with_titles(self):
        self.write("vr.md", "Intro\n# VR setup\n")
        self.write("architecture.md", "## Sub\n# Architecture\n")
        self.assertEqual(
            self.summary(),
            "# Summary\n\n- [Home](index.md)\n- [Architecture](architecture.md)\n- [VR setup](vr.md)\n",
        )

    def test_bom_is_ignored(self):
        self.write("index.md", "# Home\n", "utf-8-sig")
        self.assertIn("- [Home](index.md)", self.summary())

    def test_old_summary_is_not_a_page(self):
        self.write("SUMMARY.md", "stale, no title")
        self.assertNotIn("stale", self.summary())

    def test_missing_index(self):
        (self.src / "index.md").unlink()
        self.assertIn("index.md is missing", self.fail_message())

    def test_page_in_subfolder(self):
        self.write("sub/page.md", "# Page\n")
        self.assertIn("sub/page.md", self.fail_message())

    def test_page_without_title(self):
        self.write("setup.md", "## Only a second level\n")
        self.assertIn("setup.md: no '# ' title", self.fail_message())

    def test_broken_link_with_and_without_anchor(self):
        self.write("a.md", "# A\n[x](missing.md) and [y](gone.md#part)\n")
        message = self.fail_message()
        self.assertEqual(message.splitlines(), ["a.md: broken link to missing.md", "a.md: broken link to gone.md"])

    def test_good_external_and_anchor_links_pass(self):
        self.write("a.md", "# A\n[i](index.md#nowhere) [h](https://x.io/p.md) [m](mailto:a@b.md)\n")
        self.summary()


if __name__ == "__main__":
    unittest.main()
