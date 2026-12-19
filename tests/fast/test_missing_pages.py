"""Tests of `layeredtree.missing_pages` (`T.d~3` #y55).

Run alone with `python3 -m unittest tests.fast.test_missing_pages`.
"""

import tempfile
import unittest
from pathlib import Path
from unittest import mock

from layeredtree import missing_pages
from layeredtree.overrides import override


class MissingPagesTest(unittest.TestCase):
    """A source in a scratch directory."""

    @override
    def setUp(self) -> None:
        """A source holding one page."""
        # pylint: disable-next=consider-using-with
        scratch: str = self.enterContext(tempfile.TemporaryDirectory())
        self.top: Path = Path(scratch).resolve() / "pages"
        self.top.mkdir()
        (self.top / "SOURCE.toml").write_text("", encoding="utf-8")
        (self.top / "README.md").write_text("# Top\n", encoding="utf-8")

    def test_words(self) -> None:
        """Named from the page read; whole when it is elsewhere."""
        reading: Path = self.top / "README.md"
        self.assertEqual(
            missing_pages.page_words(self.top / "a" / "b.md", reading),
            "a/b.md",
        )
        other: Path = self.top.parent / "b.md"
        self.assertEqual(missing_pages.page_words(other, reading), str(other))

    def test_problem(self) -> None:
        """Made only as a well named page, not there yet, in a source
        that may change."""
        self.assertEqual(
            missing_pages.make_problem(self.top / "new" / "page.md"), ""
        )
        cases: list[tuple[Path, str]] = [
            (self.top / "README.md", "already there"),
            (self.top / "picture.svg", "Only a page"),
            (self.top.parent / "out.md", "in no source"),
        ]
        page: Path
        words: str
        for page, words in cases:
            with self.subTest(page=page.name):
                self.assertIn(words, missing_pages.make_problem(page))
        # A bad name, the directory's too.
        self.assertNotEqual(
            missing_pages.make_problem(self.top / "a:b" / "page.md"), ""
        )
        with mock.patch.object(
            missing_pages, "page_lock", return_value="Read only: shipped"
        ):
            self.assertEqual(
                missing_pages.make_problem(self.top / "page.md"),
                "Read only: shipped",
            )

    def test_first_text(self) -> None:
        """The title comes from the name, its capitals kept."""
        self.assertEqual(
            missing_pages.first_text(self.top / "my_CNC_tab.md"),
            "# My CNC Tab\n",
        )
        self.assertEqual(
            missing_pages.first_text(self.top / "fruit" / "README.md"),
            "# Fruit\n",
        )


if __name__ == "__main__":
    unittest.main()
