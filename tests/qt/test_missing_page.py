"""A link to a page not there yet: said, and [Make This Page] (`T.d~3`
#y55).

Run alone with `python3 -m unittest tests.qt.test_missing_page`.
"""

import unittest
from pathlib import Path
from unittest import mock

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QPushButton

from layeredtree import missing_pages
from layeredtree.gui import gui_recorder, window
from layeredtree.gui.acting import ActingTest
from layeredtree.overrides import override
from tests import FROZEN_GUIDE, qt_app

# The Preview, as `gui_state` names it.
PREVIEW: str = "window 0 > preview"


class MissingPageTest(ActingTest):
    """The example tree's window, the Preview on its first page."""

    @override
    def setUp(self) -> None:
        """The example tree, its own page previewed."""
        with mock.patch.object(window, "FIRST_VIEW", "Documentation"):
            place, self.top = qt_app.example_window(self)
        self.tree: Path = place.resolve()
        qt_app.process_events()
        self.reading: Path = self.tree / "README.md"
        self.act("preview_link", href=self.url(self.reading))
        self.assert_shown(PREVIEW, page=str(self.reading))

    @staticmethod
    def url(page: Path) -> str:
        """Return a file's address."""
        return QUrl.fromLocalFile(str(page)).toString()

    def button(self, words: str) -> QPushButton:
        """Return a button of the offer open in the Preview."""
        assert self.top.page_offer is not None
        return next(
            each
            for each in self.top.page_offer.findChildren(QPushButton)
            if each.text().replace("&", "") == words
        )

    def test_made(self) -> None:
        """Said in red, the page read staying; [Make This Page] makes
        and shows it, recorded as `page_make`; [Undo] takes it away."""
        page: Path = self.tree / "more" / "first_steps.md"
        self.act("preview_link", href="more/first_steps.md")
        self.assert_shown(
            "gui",
            message="There is no page more/first_steps.md.",
            problem=True,
        )
        self.assert_shown(PREVIEW, page=str(self.reading))
        self.assertFalse(page.exists())

        with mock.patch.object(
            gui_recorder, "step", wraps=gui_recorder.step
        ) as step:
            self.button(window.MAKE_PAGE).click()
        self.assertIn(
            gui_recorder.Call.PAGE_MAKE,
            [call.args[0] for call in step.mock_calls if call.args],
        )
        self.assertEqual(page.read_text(encoding="utf-8"), "# First Steps\n")
        self.assert_shown(PREVIEW, page=str(page))
        self.assert_shown("gui", problem=False)
        self.assertIsNone(self.top.page_offer)
        self.act("history_button", label="Undo")
        self.assertFalse(page.exists())

    def test_cancelled(self) -> None:
        """[Cancel] makes nothing; a second missing link's offer takes
        the first's place."""
        self.act("preview_link", href="one.md")
        first: object = self.top.page_offer
        self.act("preview_link", href="two.md")
        self.assertIsNot(self.top.page_offer, first)
        self.button("Cancel").click()
        self.assertIsNone(self.top.page_offer)
        self.assertFalse((self.tree / "one.md").exists())
        self.assertFalse((self.tree / "two.md").exists())

    def test_called(self) -> None:
        """`page_make` makes it too, and closes the offer."""
        page: Path = self.tree / "called.md"
        self.act("preview_link", href="called.md")
        said: object = self.act("page_make", path=str(page)).result
        self.assertEqual(said, "Made called.md; [Edit] writes it.")
        self.assertIsNone(self.top.page_offer)
        self.assert_shown(PREVIEW, page=str(page))

        # Made already: refused, its words kept.
        page.write_text("# Mine\n", encoding="utf-8")
        said = self.act("page_make", path=str(page)).result
        self.assertIn("already there", str(said))
        self.assertEqual(page.read_text(encoding="utf-8"), "# Mine\n")

    def test_read_only(self) -> None:
        """In a source that may not change: said, nothing offered."""
        missing: Path = FROZEN_GUIDE / "not_there.md"
        with mock.patch.object(
            missing_pages, "page_lock", return_value="Read only"
        ):
            self.act("preview_link", href=self.url(missing))
        self.assertIn("There is no page", self.message_shown())
        self.assertIsNone(self.top.page_offer)


if __name__ == "__main__":
    unittest.main()
