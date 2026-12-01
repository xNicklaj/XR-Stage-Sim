"""Zip the plugins' source and content, after checking them and the public docs for private details.

Usage: python package.py <folder with Plugins/ and Docs/Public/> <output folder>
Needs PRIVATE_WORDS: words that must not be published, separated by commas or new lines.
Prints the shared version. Errors never show the private text, because CI logs are public.
"""
import json
import os
import re
import sys
import zipfile
from pathlib import Path

PLUGINS = ["XRStageSim", "XRStageLink", "XRStageMoire", "StageTwinMoire"]
FOLDERS = ["Source", "Content", "Shaders", "Resources", "Config"]
# Test levels, and the assets only they use. M_XRStageTestColor isn't here: MI_Room_Dark uses it.
TEST_FILES = re.compile(
    r"XRStageSim/Content/(Tests/.*|(M_XRStageTestImage|T_CanvasTest|MI_TestColor_\w+)\.uasset)"
)
UTF16_TEXT = re.compile(rb"(?:[\t\n\r -~]\x00)+")
PRIVATE = {
    "user folder path": re.compile(rb"(?i)[\\/]users[\\/]+[^\\/\s]"),
    "IP address": re.compile(rb"(?<![\d.])(?!127\.|0\.0\.0\.0(?!\d))(?:\d{1,3}\.){3}\d{1,3}(?![\d.])"),
    "email address": re.compile(rb"(?i)[a-z0-9._+-]+@[a-z0-9-]+\.(?:[a-z0-9-]+\.)*[a-z]{2,}"),
}


def plugin_files(root):
    """Return (version, files to zip) for one plugin folder."""
    descriptor = root / f"{root.name}.uplugin"
    plugin = json.loads(descriptor.read_text("utf-8-sig"))
    for module in plugin["Modules"]:
        if not (root / "Source" / module["Name"] / f"{module['Name']}.Build.cs").is_file():
            sys.exit(f"{root.name}: missing source for {module['Name']}")
    files = [descriptor]
    for folder in FOLDERS:
        files += sorted(f for f in (root / folder).rglob("*") if f.is_file())
    return plugin["VersionName"], [f for f in files if not TEST_FILES.fullmatch(f.relative_to(root.parent).as_posix())]


def private_kinds(data, words):
    """Return the kinds of private details in some bytes, as normal or UTF-16 text."""
    # Only real UTF-16 (a zero after each character): skipping bytes in normal text makes up words.
    texts = [data, *(run[::2] for run in UTF16_TEXT.findall(data))]
    kinds = [kind for kind, pattern in PRIVATE.items() if any(pattern.search(t) for t in texts)]
    lower = data.lower()
    if any(word.encode(encoding) in lower for word in words for encoding in ("utf-8", "utf-16-le")):
        kinds.append("private word")
    return kinds


def check_private(files, words):
    """Stop if any (name, path) pair has private details in its name or contents."""
    problems = []
    for name, path in files:
        in_name = private_kinds(f"/{name}".encode(), words)
        in_file = private_kinds(path.read_bytes(), words)
        if in_name:
            problems.append(f"(name hidden): {', '.join(in_name)} in the file name")
        if in_file:
            problems.append(f"{'(name hidden)' if in_name else name}: {', '.join(in_file)}")
    if problems:
        sys.exit("Private details found:\n" + "\n".join(problems))


def main(source, out):
    words = [w.strip().lower() for w in re.split(r"[,\n]", os.environ.get("PRIVATE_WORDS", "")) if w.strip()]
    if not words:
        sys.exit("PRIVATE_WORDS is missing")

    plugins = Path(source) / "Plugins"
    docs = Path(source) / "Docs" / "Public"
    found = {name: plugin_files(plugins / name) for name in PLUGINS}

    versions = {name: version for name, (version, _) in found.items()}
    if len(set(versions.values())) != 1:
        sys.exit("VersionName must be the same in all plugins")
    version = versions[PLUGINS[0]]
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        sys.exit("VersionName must look like 0.6.0")

    to_zip = [(f.relative_to(plugins).as_posix(), f) for _, files in found.values() for f in files]
    to_publish = [(f"Docs/{f.relative_to(docs).as_posix()}", f) for f in sorted(docs.rglob("*")) if f.is_file()]
    check_private(to_zip + to_publish, words)

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out / f"XRStagePlugins-{version}.zip", "w", zipfile.ZIP_DEFLATED) as archive:
        for name, file in to_zip:
            archive.write(file, name)
    (out / "notes.md").write_text(
        "Source code for the plugins, made with Unreal Engine 5.8 on Windows. Unreal builds them on your PC, "
        "so you need Visual Studio with the C++ tools for Unreal.\n\n"
        "Copy all four folders into your project's `Plugins` folder.\n",
        "utf-8",
    )
    print(version)


if __name__ == "__main__":
    main(*sys.argv[1:])
