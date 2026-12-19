"""Pages a link names that do not exist yet (`T.d~3` #y55): how one is
named to the user, whether it may be made here, and what it starts
with.  No Qt here.
"""

from pathlib import Path

from .layers import name_problem
from .neighbor_links import SOURCE_FILE
from .page_locks import page_lock


# Function `page_words()`:
def page_words(page: Path, reading: Path) -> str:
    """Return a page's path as its reader knows it: from the page being
    read, when it is beside or below that.

    Arguments:
    * `page` (`Path`): The page named.
    * `reading` (`Path`): The page being read.

    Returns:
    * (`str`): The path, `/` between its parts.
    """
    try:
        return page.relative_to(reading.parent).as_posix()
    except ValueError:
        return str(page)


# Function `make_problem()`:
def make_problem(page: Path) -> str:
    """Return why a page may not be made, "" when it may be.

    Arguments:
    * `page` (`Path`): The page, resolved.

    Returns:
    * (`str`): Why not, or "".
    """
    if page.exists():
        return "It is already there"
    if page.suffix != ".md":
        return "Only a page (`.md`) can be made here"

    # Only inside a source, and one that may change.
    source: Path | None = next(
        (each for each in page.parents if (each / SOURCE_FILE).is_file()),
        None,
    )
    if source is None:
        return "It is in no source"
    part: str
    for part in page.relative_to(source).parts:
        why: str = name_problem(part)
        if why:
            return why
    return page_lock(page)


# Function `first_text()`:
def first_text(page: Path) -> str:
    """Return what a new page starts with: its title, from its name (a
    `README.md`'s from its directory's).

    Arguments:
    * `page` (`Path`): The page.

    Returns:
    * (`str`): The page's text.
    """
    name: str = page.parent.name if page.name == "README.md" else page.stem
    words: list[str] = name.replace("_", " ").split()
    title: str = " ".join(word[:1].upper() + word[1:] for word in words)
    return f"# {title}\n"
