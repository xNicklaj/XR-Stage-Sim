"""Run with: python -m unittest"""
import contextlib
import io
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import package

WORD = "Secretname"


class PackageTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        env = mock.patch.dict("os.environ", {"PRIVATE_WORDS": f"other, {WORD}\n"})
        env.start()
        self.addCleanup(env.stop)
        for name in package.PLUGINS:
            self.write(f"Plugins/{name}/{name}.uplugin", self.descriptor(name))
            self.write(f"Plugins/{name}/Source/{name}/{name}.Build.cs")
            self.write(f"Plugins/{name}/Content/Asset.uasset")
            self.write(f"Plugins/{name}/Binaries/Win64/UnrealEditor-{name}.dll")
            self.write(f"Plugins/{name}/Intermediate/Build.txt")
            self.write(f"Plugins/{name}/Tools/script.py")
        self.write("Docs/Public/index.md", b"# Docs at 127.0.0.1 and 0.0.0.0, Unreal 5.8.4")

    @staticmethod
    def descriptor(name, version="1.2.3"):
        return json.dumps({"VersionName": version, "Modules": [{"Name": name}]}).encode()

    def write(self, path, data=b""):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)

    def run_package(self):
        with contextlib.redirect_stdout(io.StringIO()):
            package.main(self.root, self.root / "out")

    def fail_message(self):
        with self.assertRaises(SystemExit) as stopped:
            self.run_package()
        self.assertFalse((self.root / "out").exists(), "nothing may be written when the check fails")
        return str(stopped.exception)

    def test_zips_source_and_content_only(self):
        self.run_package()
        names = zipfile.ZipFile(self.root / "out" / "XRStagePlugins-1.2.3.zip").namelist()
        self.assertEqual(len(names), 3 * len(package.PLUGINS))
        self.assertIn("XRStageSim/Source/XRStageSim/XRStageSim.Build.cs", names)

    def test_leaves_out_test_stages_only(self):
        content = "Plugins/XRStageSim/Content/"
        for name in ("Tests/Level.umap", "Tests/Sub/X.uasset", "M_XRStageTestImage.uasset",
                     "T_CanvasTest.uasset", "MI_TestColor_Mid.uasset", "MI_TestColor_PosX.uasset"):
            self.write(content + name)
        self.write(content + "M_XRStageTestColor.uasset")
        self.run_package()
        names = zipfile.ZipFile(self.root / "out" / "XRStagePlugins-1.2.3.zip").namelist()
        sim = [n for n in names if n.startswith("XRStageSim/Content/")]
        self.assertEqual(sorted(sim), ["XRStageSim/Content/Asset.uasset", "XRStageSim/Content/M_XRStageTestColor.uasset"])

    def test_stops_on_missing_source(self):
        (self.root / "Plugins/XRStageLink/Source/XRStageLink/XRStageLink.Build.cs").unlink()
        self.assertIn("XRStageLink: missing source", self.fail_message())

    def test_stops_on_different_versions(self):
        self.write("Plugins/XRStageMoire/XRStageMoire.uplugin", self.descriptor("XRStageMoire", "9.9.9"))
        self.assertIn("VersionName must be the same", self.fail_message())

    def test_stops_without_private_words(self):
        for value in ("", " , \n"):
            with self.subTest(value=value), mock.patch.dict("os.environ", {"PRIVATE_WORDS": value}):
                self.assertIn("PRIVATE_WORDS is missing", self.fail_message())

    def test_finds_private_details_without_showing_them(self):
        cases = {
            "C:\\Users\\someone\\x": "user folder path",
            "C:\\\\Users\\\\someone\\\\x": "user folder path",
            "../../Users/someone/x": "user folder path",
            "ws://100.64.1.2:8080": "IP address",
            "192.168.0.10": "IP address",
            "someone@mail.example.com": "email address",
            WORD.upper(): "private word",
            f"my{WORD.lower()}file": "private word",
        }
        files = ["Plugins/XRStageSim/Content/Asset.uasset", "Plugins/XRStageSim/Source/A.cpp", "Docs/Public/extra/page.md"]
        for text, kind in cases.items():
            encodings = [text.encode(), b"ab" + text.encode("utf-16-le"), b"abc" + text.encode("utf-16-le")]
            for data in encodings:
                for file in files:
                    with self.subTest(text=text, data=data[:8], file=file):
                        self.write(file, b"\0\1" + data + b"\0\0\1")
                        message = self.fail_message()
                        self.assertIn(kind, message)
                        self.assertIn(Path(file).name, message)
                        for private in (text, "someone", "100.64", "192.168", WORD.lower()):
                            self.assertNotIn(private.lower(), message.lower())
                        (self.root / file).write_bytes(b"")

    def test_ignores_words_made_by_skipping_letters(self):
        # "wxoxrxdx" reads "word" when every second letter is skipped.
        with mock.patch.dict("os.environ", {"PRIVATE_WORDS": "word"}):
            for data in (b"wxoxrxdx", b" wxoxrxdx"):
                self.write("Plugins/XRStageSim/Source/A.cpp", data)
                self.run_package()

    def test_hides_private_file_names(self):
        self.write(f"Docs/Public/{WORD}.png")
        message = self.fail_message()
        self.assertIn("(name hidden): private word in the file name", message)
        self.assertNotIn(WORD.lower(), message.lower())


if __name__ == "__main__":
    unittest.main()
