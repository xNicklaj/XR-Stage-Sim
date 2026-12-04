"""Write SUMMARY.md for mdBook from the pages in a docs folder, and check links between pages.

Usage: python summary.py <docs folder>
Prints nothing on success. On failure exits non-zero with one line per problem.
"""
import re
import sys
from pathlib import Path

LINK = re.compile(r"\]\(([^)\s#]+\.md)(?:#[^)\s]*)?\)")
SCHEME = re.compile(r"[a-z][a-z0-9+.-]*:", re.I)


def main(src):
    src = Path(src)
    problems = [f"{f.relative_to(src).as_posix()}: pages must be directly in the docs folder"
                for f in sorted(src.rglob("*.md")) if f.parent != src]
    names = sorted(f.name for f in src.glob("*.md") if f.name != "SUMMARY.md")
    if "index.md" not in names:
        problems.append("index.md is missing")
    else:
        names.remove("index.md")
        names.insert(0, "index.md")
    entries = []
    for name in names:
        text = (src / name).read_text("utf-8-sig")
        title = next((line[2:].strip() for line in text.splitlines() if line.startswith("# ")), None)
        if title:
            entries.append(f"- [{title}]({name})")
        else:
            problems.append(f"{name}: no '# ' title")
        for target in LINK.findall(text):
            if not SCHEME.match(target) and target.removeprefix("./") not in names:
                problems.append(f"{name}: broken link to {target}")
    if problems:
        sys.exit("\n".join(problems))
    (src / "SUMMARY.md").write_text("# Summary\n\n" + "\n".join(entries) + "\n", "utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
