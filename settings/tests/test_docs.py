"""The README headings the app links to exist (#120)."""

import re
from pathlib import Path

import pytest

SETTINGS = Path(__file__).resolve().parents[1]
REPO = SETTINGS.parent
LINK = re.compile(r"github\.com/PascalBrus/hyprland-layout(?:/blob/master/(settings/README\.md)|)#([\w-]+)")


def anchors(readme: Path) -> set[str]:
    """GitHub's anchor for each heading: lower case, punctuation dropped, spaces as dashes."""
    found = set()
    for line in readme.read_text().splitlines():
        heading = re.match(r"#+ (.*)", line)
        if heading:
            text = re.sub(r"[^\w\- ]", "", heading.group(1).lower())
            found.add(text.replace(" ", "-"))
    return found


def links():
    for source in sorted(SETTINGS.glob("*.py")):
        for readme, anchor in LINK.findall(source.read_text()):
            yield pytest.param(readme or "README.md", anchor, id=f"{source.name}:{readme or 'README.md'}#{anchor}")


@pytest.mark.parametrize("readme, anchor", list(links()))
def test_each_readme_anchor_the_app_links_to_exists(readme, anchor):
    assert anchor in anchors(REPO / readme)


def test_the_app_links_to_the_autoreload_note_and_uninstalling():
    found = {(r, a) for r, a in LINK.findall((SETTINGS / "app.py").read_text())}

    assert {("settings/README.md", "autoreload-off"), ("settings/README.md", "uninstall")} <= found
