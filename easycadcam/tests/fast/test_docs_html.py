"""Tests for `layeredtree.docs_html`: what is generated."""


# Its set-up is also in `layeredtree`'s `test_docs_html`, which these tests
# can not import (R0801, `T.t~5` #S7).
# pylint: disable=duplicate-code

import unittest
from pathlib import Path
from unittest import mock

from layeredtree import doc_contents, docs_html

from easycadcam.program.shops import EXAMPLE_SHOP
from tests.scratch_dir import ScratchDirTest

START: str = doc_contents.START
END: str = doc_contents.END


class GenerateTest(ScratchDirTest):
    """A scratch tree of pages, generated."""

    def test_kind_pages(self) -> None:
        """A `shop/` page gets its kinds' part (`doc_pages`, #c49)."""
        self.write("README.md", "# Top\n")
        self.write("example_shop/README.md", "# The Shop\n")
        self.write("example_shop/tools/README.md", "# Tools\n")
        self.write("example_shop/tools/drill/README.md", "# Drills\n")
        files: dict[Path, str] = docs_html.generate(self.top).files
        drills: str = files[self.top / "example_shop/tools/drill/README.md"]
        self.assertIn("## The `drill` Kind", drills)
        self.assertIn(
            "## The `shop` Kind", files[self.top / "example_shop/README.md"]
        )
        self.assertNotIn("Kind", files[self.top / "README.md"])


class RefreshShopTest(ScratchDirTest):
    """A shop's generated files made again (#c65)."""

    def test_example_shop_left_alone(self) -> None:
        """The example shop's pages are the package's: a shop's refresh
        leaves them (`T.d~8` #L3), even when one is out of date."""
        with mock.patch.object(
            docs_html, "shop_files", return_value={self.top / "x.md": "x"}
        ):
            self.assertEqual(docs_html.refresh_shop(EXAMPLE_SHOP), [])
        self.assertFalse((self.top / "x.md").exists())


class ShippedTest(unittest.TestCase):
    """The shipped documents' generated files (#c59)."""

    def test_up_to_date(self) -> None:
        """`docs/`'s generated files match its pages (if not:
        `python3 -m layeredtree.docs_html`)."""
        top: Path
        for top in docs_html.TOPS:
            generated: docs_html.Generated = docs_html.generate(top)
            self.assertEqual(generated.problems, ())
            self.assertEqual(docs_html.stale(generated), [])


class FrontCopyTest(unittest.TestCase):
    """The top-level `README.md`, GitHub's copy of the front page
    (`T.ge~4` #o08, #S2)."""

    def test_links_from_the_top(self) -> None:
        """Its links are rewritten from the top, one to another source
        its published address (`T.d~3` #S7); no link goes up."""
        text: str = next(iter(docs_html.front_copy().files.values()))
        self.assertIn(
            "(https://github.com/waynegramlich/layeredtree/blob/main/"
            "layeredtree/guide/README.md)",
            text,
        )
        self.assertNotIn("](/LT/", text)
        self.assertIn("(easycadcam/layers/guide/downloading.md)", text)
        self.assertIn("(easycadcam/LICENSE)", text)
        self.assertNotIn("](../", text)
        self.assertIn("edit that, not this", text.splitlines()[0])


if __name__ == "__main__":
    unittest.main()
