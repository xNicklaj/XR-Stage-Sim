"""Write SUMMARY.md for mdBook from the pages in a docs folder, and check links between pages.

Usage: python summary.py <docs folder>
Only *.md files directly in the folder are pages; subfolders are ignored (not listed, not checked).
A page is titled by its link text in index.md's "Table of Contents" list (first mention), else by its first '# ' line
(outside code fences), else by its file name ('index.md' -> Home).
Pages follow index.md, then the order of the links under index.md's "Table of Contents" heading, then the rest by file name.
Prints nothing on success. On failure exits non-zero with one line per problem.
"""
import re
import sys
from pathlib import Path

LINK = re.compile(r"\]\(([^)\s#]+\.md)(?:#[^)\s]*)?\)")
# shortcut: link text holding ']' (escaped or nested) is not read, so that page's title falls back to its
# '# ' heading (its order is kept); widen the pattern if a TOC entry ever needs one.
TOC_LINK = re.compile(r"(?:\[([^\]]*))?" + LINK.pattern)
SCHEME = re.compile(r"[a-z][a-z0-9+.-]*:", re.I)


FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")


def prose_lines(text):
    """Yield the lines outside fenced code blocks (CommonMark: same character, at least as long)."""
    fence = None
    for line in text.splitlines():
        found = FENCE.fullmatch(line)
        if fence is None:
            if found and not (found[1][0] == "`" and "`" in found[2]):
                fence = found[1]
            else:
                yield line
        elif found and found[1][0] == fence[0] and len(found[1]) >= len(fence) and not found[2].strip():
            fence = None


HEADING = re.compile(r" {0,3}#{1,6}[ 	]+(.*?)(?:[ 	]+#+)?[ 	]*")


def toc_order(lines):
    """(page name, link text) for links under the first 'Table of Contents' heading, in order, until the next heading."""
    section = None
    for line in lines:
        heading = HEADING.fullmatch(line)
        if section is None:
            if heading and heading[1].casefold() == "table of contents":
                section = []
        elif heading:
            break
        else:
            section += ((t.removeprefix("./"), text.strip()) for text, t in TOC_LINK.findall(line))
    return section or []


def file_title(name):
    if name == "index.md":
        return "Home"
    words = name[:-3].replace("-", " ").replace("_", " ")
    return words[:1].upper() + words[1:]


def main(src):
    src = Path(src)
    problems = []
    listed = {}
    names = sorted(f.name for f in src.glob("*.md") if f.name != "SUMMARY.md")
    if "index.md" not in names:
        problems.append("index.md is missing")
    else:
        for n, text in toc_order(prose_lines((src / "index.md").read_text("utf-8-sig"))):
            if n in names and n != "index.md":
                listed.setdefault(n, text)
        names = ["index.md", *listed, *(n for n in names if n != "index.md" and n not in listed)]
    entries = []
    for name in names:
        lines = list(prose_lines((src / name).read_text("utf-8-sig")))
        title = listed.get(name) or next((line[2:].strip() for line in lines if line.startswith("# ")), "") or file_title(name)
        title = title.replace("[", r"\[").replace("]", r"\]")
        entries.append(f"- [{title}]({name})")
        for target in LINK.findall("\n".join(lines)):
            if not SCHEME.match(target) and target.removeprefix("./") not in names:
                problems.append(f"{name}: broken link to {target}")
    if problems:
        sys.exit("\n".join(problems))
    (src / "SUMMARY.md").write_text("# Summary\n\n" + "\n".join(entries) + "\n", "utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
