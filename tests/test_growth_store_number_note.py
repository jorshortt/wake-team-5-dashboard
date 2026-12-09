"""Issue #61: the shrinkers chart says some drops are stores that changed store number.

Dashboard review finding 1: eight of the ten Q3 2026 shrinkers reopened under a
new store number, so their "drop" is a name change, not lost sales.
"""
from tests.test_screen_growth import screen4  # noqa: F401  (the fixture)


def _page_text(app) -> str:
    parts = []
    for kind in ("subheader", "caption", "markdown", "info"):
        parts += [str(element.value) for element in getattr(app, kind)]
    return " ".join("\n".join(parts).split())


def test_shrinkers_note_mentions_new_store_numbers(screen4):  # noqa: F811
    text = _page_text(screen4)
    assert "new store number" in text, (
        "Growth and shrinkage does not warn that some shrinkers changed store number")
    assert "not lost sales" in text, "The note does not say these drops are not lost sales"
