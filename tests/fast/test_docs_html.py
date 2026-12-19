"""Tests for `layeredtree.docs_html`: what is generated, and a page's
HTML."""

import contextlib
import io
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from layeredtree import application, doc_contents, docs_html
from tests import INSTALLED
from tests.scratch_dir import ScratchDirTest

START: str = doc_contents.START
END: str = doc_contents.END


class GenerateTest(ScratchDirTest):
    """A scratch tree of pages, generated."""

    def test_summary(self) -> None:
        """Pages in order, a directory's pages under its README; by
        mdBook's rules, the top page a prefix chapter (`T.d~8` #S7)."""
        self.write("README.md", "# *Top*\n")
        self.write("b.md", "Text\n\n## B `Page`\n")
        self.write("a.md", "# A\n")
        self.write("guide/README.md", "# Guide\n")
        self.write("guide/one.md", "# One\n")
        self.write("pictures/x.svg", "<svg/>\n")
        self.write("_order.toml", 'first = ["b.md"]\n')
        generated: docs_html.Generated = docs_html.generate(self.top)
        self.assertEqual(generated.problems, ())
        text: str = generated.files[self.top / "SUMMARY.md"]
        self.assertEqual(
            text.splitlines()[0:1] + text.splitlines()[4:],
            [
                "# Top",
                "[Top](README.md)",
                "",
                "* [B Page](b.md)",
                "* [Guide](guide/README.md)",
                "  * [One](guide/one.md)",
                "* [A](a.md)",
            ],
        )

    def test_shop_summary(self) -> None:
        """A shop with its own page gets its `SUMMARY.md`, a directory
        without pages left out; one without a page gets none."""
        self.write("README.md", "# My Shop\n")
        self.write("shop.toml", 'name = "Mine"\n')
        self.write("tools/README.md", "# Tools\n")
        self.write("tools/drill/README.md", "# Drills\n")
        self.write("stock/x.toml", "a = 1\n")
        files: dict[Path, str] = docs_html.shop_files(self.top)
        self.assertEqual(
            files[self.top / "SUMMARY.md"].splitlines()[4:],
            [
                "[My Shop](README.md)",
                "",
                "* [Tools](tools/README.md)",
                "  * [Drills](tools/drill/README.md)",
            ],
        )
        self.assertEqual(list(files), [self.top / "SUMMARY.md"])
        (self.top / "README.md").unlink()
        self.assertNotIn(
            self.top / "SUMMARY.md", docs_html.shop_files(self.top)
        )

    def test_mdbook(self) -> None:
        """`mdbook build` takes the package's `SUMMARY.md`, when
        installed (`T.d~8` #S7)."""
        mdbook: str | None = shutil.which("mdbook")
        if mdbook is None:
            self.skipTest("mdbook is not installed")
        source: Path = Path(docs_html.DOCS)
        book: Path = self.top / "book"
        shutil.copytree(
            source,
            book / "src",
            ignore=shutil.ignore_patterns("*.py", "__pycache__"),
        )
        (book / "book.toml").write_text(
            '[book]\ntitle = "easycadcam"\n',
            encoding="utf-8",
            newline="\n",
        )
        done: subprocess.CompletedProcess[str] = subprocess.run(
            [mdbook, "build", str(book)],
            capture_output=True,
            text=True,
            check=False,
            timeout=120,
        )
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_navigation(self) -> None:
        """[Home] [Up] [Prev] [Next] and the path, top and bottom;
        reading order is directories first (`dir_order`)."""
        self.write("README.md", "# Top\n")
        self.write("a.md", "# A\n")
        self.write("guide/README.md", "# Guide\n")
        self.write("guide/one.md", "# One\n")
        self.write("guide/deep/README.md", "# Deep\n")
        self.write("guide/deep/two.md", "# Two\n")
        self.write("_order.toml", 'first = ["guide"]\n')
        bars: dict[Path, str] = docs_html.navigation(
            self.top,
            [
                (self.top / "README.md", 0),
                *docs_html.reading_order(self.top, self.top, 0, []),
            ],
        )

        def nav_bar(name: str) -> str:
            """Return a page's bar, checked to be in its HTML twice."""
            found: str = bars[self.top / name]
            page: str = docs_html.to_html("# X\n", "X", found, str)
            self.assertEqual(page.count(found), 2, name)
            return found.rstrip("\n")

        self.assertEqual(
            nav_bar("guide/deep/two.md"),
            '<nav class="bar"><a href="../../README.html">Home</a> '
            '<a href="README.html">Up</a> '
            '<a href="README.html">Prev</a> '
            '<a href="../one.html">Next</a> '
            '<span class="path"><a href="../../README.html">Top</a>'
            ' &rsaquo; <a href="../README.html">Guide</a>'
            ' &rsaquo; <a href="README.html">Deep</a>'
            " &rsaquo; Two</span></nav>",
        )
        self.assertEqual(
            nav_bar("README.md"),
            '<nav class="bar"><span class="off">Home</span> '
            '<span class="off">Up</span> '
            '<span class="off">Prev</span> '
            '<a href="guide/README.html">Next</a> '
            '<span class="path">Top</span></nav>',
        )
        self.assertIn('<a href="README.html">Up</a>', nav_bar("a.md"))
        self.assertIn('<a href="guide/one.html">Prev</a>', nav_bar("a.md"))
        self.assertIn('<span class="off">Next</span>', nav_bar("a.md"))
        self.assertIn('<a href="README.html">Up</a>', nav_bar("guide/one.md"))
        self.assertIn("Contents</span>", nav_bar("SUMMARY.md"))

    def test_missing_readme(self) -> None:
        """A directory of pages needs its `README.md`; nothing is made."""
        self.write("README.md", "# Top\n")
        self.write("guide/one.md", "# One\n")
        generated: docs_html.Generated = docs_html.generate(self.top)
        self.assertEqual(
            generated.problems, ("guide: pages but no `README.md`",)
        )
        self.assertEqual(generated.files, {})

    def test_front_listing(self) -> None:
        """A guide with `[contents]` lists its pages in the front page
        its schema names, its links from there; not enabled, or a
        page inside the guide or another part, none (`T.d~3` #u87)."""
        self.write("__init__.py", "")
        front: Path = self.write(
            "README.md", f"# Front\n\n{START}\n{END}\n"
        ).resolve()
        guide: Path = self.write("guide/README.md", "# Guide\n").parent
        self.write("guide/a.md", "# A\n")
        names: str = '[sections]\ntree = "../README.md"\n'
        enabled: str = "[contents]\nenable = true\n"
        here: mock.Mock = mock.Mock(project=self.top)
        with mock.patch(
            "layeredtree.docs_html.identity.current", return_value=here
        ):
            problems: list[str] = []
            self.write("guide/SCHEMA.toml", names)
            self.assertEqual(docs_html.front_listing(guide, problems), {})
            self.write("guide/SCHEMA.toml", names + enabled)
            files: dict[Path, str] = docs_html.front_listing(guide, problems)
            self.assertEqual(list(files), [front])
            self.assertIn("* [A](guide/a.md)", files[front])
            self.assertEqual(problems, [])
            self.assertIn(front, docs_html.generate(guide).files)

            # None wanted there (#y56).
            self.write(
                "guide/SCHEMA.toml", f"{names}{enabled}front_list = false\n"
            )
            self.assertEqual(docs_html.front_listing(guide, problems), {})
            self.write("guide/SCHEMA.toml", names + enabled)

            # One edited by hand is said.
            front.write_text(f"{START}\nMine.\n{END}\n", encoding="utf-8")
            docs_html.front_listing(guide, problems)
            self.assertEqual(len(problems), 1)
            self.assertIn("edited by hand", problems[0])

            # A page inside the guide, or of another part.
            self.write(
                "guide/SCHEMA.toml",
                '[sections]\ntree = "README.md"\n' + enabled,
            )
            self.assertEqual(docs_html.front_listing(guide, []), {})
            self.write("guide/SCHEMA.toml", names + enabled)
            here.project = guide
            self.assertEqual(docs_html.front_listing(guide, []), {})

    def test_hand_edited_contents(self) -> None:
        """A hand-edited table of contents stops everything."""
        self.write("README.md", "# Top\n\n" + START + "\nMine.\n" + END + "\n")
        generated: docs_html.Generated = docs_html.generate(self.top)
        self.assertEqual(len(generated.problems), 1)
        self.assertIn("edited by hand", generated.problems[0])
        self.assertEqual(generated.files, {})

    def test_html(self) -> None:
        """Headings get GitHub's anchors; each link is the one given for
        it, an image left as written."""
        page: str = docs_html.to_html(
            "# Notes\n"
            "## Notes\n"
            "## Speeds & `Feeds`\n"
            "[a](other.md#x) [b](sub/README.md) [c](#notes-1) "
            "[d](https://example.com/x.md) ![e](x.svg)\n"
            "\n"
            "| A | B |\n"
            "|---|---|\n"
            "| 1 | 2 |\n",
            "Notes & More",
            "",
            lambda target: f"to:{target}",
        )
        for wanted in (
            '<h1 id="notes">',
            '<h2 id="notes-1">',
            '<h2 id="speeds--feeds">',
            'href="to:other.md#x"',
            'href="to:sub/README.md"',
            'href="to:#notes-1"',
            'href="to:https://example.com/x.md"',
            'src="x.svg"',
            "<td>2</td>",
            "<title>Notes &amp; More</title>",
        ):
            self.assertIn(wanted, page)

    def test_stale(self) -> None:
        """Generated files are stale until written, then current; a
        title changed changes the lists that show it."""
        self.write("README.md", f"# Top\n\n{START}\n{END}\n")
        self.write("one.md", "# One\n")
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(docs_html.main([str(self.top)]), 0)
        self.assertIn("SUMMARY.md", printed.getvalue())
        self.assertEqual(list(self.top.rglob("*.html")), [])
        generated: docs_html.Generated = docs_html.generate(self.top)
        self.assertEqual(docs_html.stale(generated), [])
        self.write("two.md", "# Two\n")
        self.write("one.md", "# One, changed\n")
        self.assertEqual(
            docs_html.stale(docs_html.generate(self.top)),
            [self.top / "README.md", self.top / "SUMMARY.md"],
        )

        # A new order changes the lists, not the pages.
        with contextlib.redirect_stdout(io.StringIO()):
            docs_html.main([str(self.top)])
        self.write("_order.toml", 'first = ["two.md"]\n')
        self.assertEqual(
            docs_html.stale(docs_html.generate(self.top)),
            [self.top / "README.md", self.top / "SUMMARY.md"],
        )

    def test_diagram(self) -> None:
        """A diagram's `.svg` is made beside it, stale when the diagram
        changes; one that can not be read is a problem (`T.ge~4`
        #S4)."""
        self.write("README.md", "# Top\n\n![Layers](layers.svg)\n")
        label: str = (
            'kind = "diagram"\nformat = "1.0"\n\n[[labels]]\n'
            'text = "Tree"\nat = [0.0, 0.0]\n'
        )
        self.write("layers.diagram.toml", label)
        self.write(".hidden/x.diagram.toml", "not read")
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(docs_html.main([str(self.top)]), 0)
        self.assertIn("layers.svg", printed.getvalue())
        drawing: str = (self.top / "layers.svg").read_text(encoding="utf-8")
        self.assertIn("<svg", drawing)
        self.assertEqual(docs_html.stale(docs_html.generate(self.top)), [])
        self.write("layers.diagram.toml", label.replace("Tree", "Trees"))
        self.assertEqual(
            docs_html.stale(docs_html.generate(self.top)),
            [self.top / "layers.dark.svg", self.top / "layers.svg"],
        )
        self.write("layers.diagram.toml", 'kind = "outline"\n')
        generated: docs_html.Generated = docs_html.generate(self.top)
        self.assertEqual(len(generated.problems), 1)
        self.assertIn("layers.diagram.toml", generated.problems[0])
        self.write("shop.toml", 'name = "Home"\n')
        self.write("layers.diagram.toml", label)
        (self.top / "layers.svg").unlink()
        self.assertIn(
            self.top / "layers.svg", docs_html.refresh_shop(self.top)
        )


class RefreshShopTest(ScratchDirTest):
    """A shop's generated files made again at the GUI's start (#c65)."""

    def test_refresh(self) -> None:
        """Written when out of date; a page is left as written, with no
        `.html` beside it, and hidden files are left."""
        self.write("README.md", "# Home\n")
        self.write("tools/README.md", "# Tools\n")
        self.write("tools/a.md", "# A\n\n[b](b.md)\n")
        self.write(".git/README.md", "# X\n")
        self.assertEqual(
            docs_html.refresh_shop(self.top), [self.top / "SUMMARY.md"]
        )
        self.assertEqual(list(self.top.rglob("*.html")), [])
        self.assertEqual(docs_html.refresh_shop(self.top), [])


class RefreshPagesTest(ScratchDirTest):
    """An editable tree of pages made again after a save (`T.ge~4`
    #s30)."""

    def test_refresh(self) -> None:
        """A page's new title reaches the contents and `SUMMARY.md`;
        only what changed is written, and a tree read only, or with a
        problem, is left as it is."""
        self.write("README.md", f"# Top\n\n{START}\n{END}\n")
        self.write("a.md", "# Old Title\n")
        written: list[Path]
        problems: list[str]

        # Never generated (no `SUMMARY.md`, or one written by hand):
        # left alone (#s27).
        self.assertEqual(docs_html.refresh_pages([self.top]), ([], []))
        self.assertFalse((self.top / "SUMMARY.md").exists())
        self.write("SUMMARY.md", "# My book\n\n* [A](a.md)\n")
        self.assertEqual(docs_html.refresh_pages([self.top]), ([], []))
        self.write("SUMMARY.md", docs_html.GENERATED)
        written, problems = docs_html.refresh_pages([self.top])
        self.assertEqual(problems, [])
        self.assertIn(self.top / "README.md", written)
        self.write("a.md", "# New Title\n")
        written, problems = docs_html.refresh_pages([self.top])
        self.assertEqual(problems, [])
        self.assertIn(
            "[New Title](a.md)",
            (self.top / "README.md").read_text(encoding="utf-8"),
        )
        self.assertIn(
            "[New Title](a.md)",
            (self.top / "SUMMARY.md").read_text(encoding="utf-8"),
        )
        self.assertEqual(docs_html.refresh_pages([self.top]), ([], []))

        # Read only: nothing written.
        self.write("a.md", "# Newer\n")
        with mock.patch.object(
            application.current(),
            "read_only",
            return_value="Read only",
        ):
            self.assertEqual(docs_html.refresh_pages([self.top]), ([], []))
        self.assertNotIn(
            "Newer", (self.top / "README.md").read_text(encoding="utf-8")
        )

        # A hand-edited table of contents: said, nothing written.
        self.write("README.md", f"# Top\n\n{START}\nMine.\n{END}\n")
        written, problems = docs_html.refresh_pages([self.top])
        self.assertEqual(written, [])
        self.assertEqual(len(problems), 1)
        self.assertIn("edited by hand", problems[0])


class FrontCopyTest(unittest.TestCase):
    """The top-level `README.md`, GitHub's copy of the front page
    (`T.ge~4` #o08, #S2)."""

    # A property of the repository: an installed package (the daily
    # release check's `venv`, `pyz`) has no front page beside it.
    @unittest.skipIf(INSTALLED, "the package is installed, not here")
    def test_current(self) -> None:
        """The committed copy is current, so GitHub shows the front
        page as it is."""
        generated: docs_html.Generated = docs_html.front_copy()
        self.assertEqual(generated.problems, ())
        self.assertEqual(docs_html.stale(generated), [])

    def test_written(self) -> None:
        """`docs_html` with no tree named writes the copy."""
        with tempfile.TemporaryDirectory() as scratch:
            copy: Path = Path(scratch) / "README.md"
            made: docs_html.Generated = docs_html.Generated(
                {copy: "# Copy\n"}, ()
            )
            with (
                mock.patch.object(docs_html, "TOPS", ()),
                mock.patch.object(docs_html, "front_copy", return_value=made),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(docs_html.main([]), 0)
            self.assertEqual(copy.read_text(encoding="utf-8"), "# Copy\n")

    def test_after_trees(self) -> None:
        """The copy is made after the trees' files are written, so a
        table of contents changed in this run is in it (#u47)."""
        with tempfile.TemporaryDirectory() as scratch:
            page: Path = Path(scratch) / "page.md"
            seen: list[bool] = []

            # The front copy notes whether the tree's page was there.
            def front() -> docs_html.Generated:
                seen.append(page.exists())
                return docs_html.Generated({}, ())

            tree: docs_html.Generated = docs_html.Generated(
                {page: "# Page\n"}, ()
            )
            with (
                mock.patch.object(docs_html, "TOPS", (Path(scratch),)),
                mock.patch.object(docs_html, "generate", return_value=tree),
                mock.patch.object(docs_html, "front_copy", side_effect=front),
                contextlib.redirect_stdout(io.StringIO()),
            ):
                self.assertEqual(docs_html.main([]), 0)
            self.assertEqual(seen, [True])


if __name__ == "__main__":
    unittest.main()
