from __future__ import annotations

import re
from pathlib import Path

_RST_MARKDOWN_LINK = re.compile(
    r"\[[^\]]+\]\([^)]*\.rst(?:#[^)]*)?\)|"
    r"^\s*\[[^\]]+\]:\s*\S+\.rst(?:#[^\s]+)?",
    re.MULTILINE,
)


def test_user_facing_markdown_links_do_not_reference_rst_docs() -> None:
    markdown_files = [
        Path("README.md"),
        *Path("docs").rglob("*.md"),
        *Path("examples").rglob("*.md"),
    ]

    for path in markdown_files:
        text = path.read_text(encoding="utf-8")
        assert _RST_MARKDOWN_LINK.search(text) is None, (
            f"{path} contains a user-facing link to an .rst document"
        )
