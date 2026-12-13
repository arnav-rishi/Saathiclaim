"""Static checks for the HTML pages (accessibility + SEO findings from the ArgosX scan)."""
from html.parser import HTMLParser
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "static"
PAGES = ["index.html", "claim.html", "adjuster.html"]


class Headings(HTMLParser):
    def __init__(self):
        super().__init__()
        self.levels: list[int] = []

    def handle_starttag(self, tag, attrs):
        if len(tag) == 2 and tag[0] == "h" and tag[1].isdigit():
            self.levels.append(int(tag[1]))


@pytest.mark.parametrize("page", PAGES)
def test_heading_levels_only_increase_by_one(page):
    p = Headings()
    p.feed((STATIC / page).read_text(encoding="utf-8"))
    prev = 0
    for lvl in p.levels:
        assert lvl <= prev + 1, f"{page}: heading h{lvl} follows h{prev} (skips a level): {p.levels}"
        prev = lvl


class Landmarks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.stack: list[tuple[str, bool]] = []
        self.mains: list[bool] = []          # hidden flag per <main>
        self.start_in_main = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "main":
            self.mains.append("hidden" in a)
        if a.get("id") == "start":
            self.start_in_main = any(t == "main" for t, _ in self.stack)
        if tag not in ("img", "br", "input", "meta", "link", "path"):
            self.stack.append((tag, "hidden" in a))

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break


@pytest.mark.parametrize("page", PAGES)
def test_exactly_one_visible_main_landmark(page):
    p = Landmarks()
    p.feed((STATIC / page).read_text(encoding="utf-8"))
    assert len(p.mains) == 1, f"{page}: expected one <main>, found {len(p.mains)}"
    assert p.mains[0] is False, f"{page}: the only <main> is hidden"


def test_landing_content_is_inside_main():
    p = Landmarks()
    p.feed((STATIC / "index.html").read_text(encoding="utf-8"))
    assert p.start_in_main, "index.html: #start (landing content) is outside <main>"
