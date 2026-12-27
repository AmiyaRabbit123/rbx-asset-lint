import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from rbx_asset_lint import __version__
from rbx_asset_lint.cli import main

from . import builders as b


class CliCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.write("good.fbx", b.fbx(meshes=[b.cube()]))

    def write(self, name, data):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
        return str(path)

    def run_cli(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = main([str(a) for a in arguments])
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()


class ExitCodeTests(CliCase):
    def test_clean_files_exit_0(self):
        code, out, _ = self.run_cli(self.folder)
        self.assertEqual(code, 0)
        self.assertIn("1 file checked", out)

    def test_errors_exit_1(self):
        self.write("bad.fbx", b.fbx(meshes=[b.cube(face_materials=[0, 0, 0, 1, 1, 1])]))
        code, out, _ = self.run_cli(self.folder)
        self.assertEqual(code, 1)
        self.assertIn("RBX103", out)

    def test_warnings_exit_1_only_when_strict(self):
        self.write("open.fbx", b.fbx(meshes=[b.cube(faces=b.CUBE_FACES[:-1])]))
        self.assertEqual(self.run_cli(self.folder)[0], 0)
        self.assertEqual(self.run_cli("--strict", self.folder)[0], 1)

    def test_a_missing_path_exits_2(self):
        code, _, err = self.run_cli(self.folder / "nope.fbx")
        self.assertEqual(code, 2)
        self.assertIn("nope.fbx", err)

    def test_an_unreadable_file_is_a_finding_and_the_others_are_still_checked(self):
        self.write("broken.glb", b"nope")
        code, out, _ = self.run_cli(self.folder)
        self.assertEqual(code, 1)
        self.assertIn("RBX001", out)
        self.assertIn("2 files checked", out)


class SelectionTests(CliCase):
    def test_folders_are_searched_and_other_files_ignored(self):
        self.write("deep/er/a.PNG", b.png())
        self.write("notes.txt", "hello")
        self.assertIn("2 files checked", self.run_cli(self.folder)[1])

    def test_exclude_patterns_from_the_config_are_skipped(self):
        self.write("backup/old/bad.glb", b"nope")
        config = self.write("rbx-asset-lint.json", json.dumps({"exclude": ["backup/*"]}))
        code, out, _ = self.run_cli("--config", config, self.folder)
        self.assertEqual((code, "1 file checked" in out), (0, True))

    def test_an_image_is_named_after_its_file(self):
        self.write("rock_roughness.png", b.png(color=2))
        self.assertIn("RBX402", self.run_cli(self.folder)[1])


class ConfigTests(CliCase):
    def test_limits_and_severities_come_from_the_config(self):
        config = self.write("c.json", json.dumps({"max_triangles": 4, "rules": {"RBX101": "warning"}}))
        code, out, _ = self.run_cli("--config", config, self.folder)
        self.assertEqual(code, 0)
        self.assertIn("warning RBX101", out)

    def test_mistakes_in_the_config_exit_2_and_name_the_mistake(self):
        cases = {"RBX999": {"rules": {"RBX999": "off"}}, "loud": {"rules": {"RBX101": "loud"}},
                 "max_tris": {"max_tris": 4}, "max_triangles": {"max_triangles": "4"}}
        for word, content in cases.items():
            with self.subTest(word):
                code, _, err = self.run_cli("--config", self.write("c.json", json.dumps(content)), self.folder)
                self.assertEqual(code, 2)
                self.assertIn(word, err)

    def test_invalid_json_exits_2(self):
        self.assertEqual(self.run_cli("--config", self.write("c.json", "{"), self.folder)[0], 2)


class FormatTests(CliCase):
    def setUp(self):
        super().setUp()
        self.bad = self.write("bad.fbx", b.fbx(meshes=[b.cube("Crate", face_materials=[0, 0, 0, 1, 1, 1])]))

    def test_json(self):
        report = json.loads(self.run_cli("--format", "json", self.folder)[1])
        self.assertEqual(report["files_checked"], 2)
        self.assertEqual([(f["rule"], f["severity"], f["subject"]) for f in report["findings"]],
                         [("RBX103", "error", "Crate")])

    def test_github_annotations_escape_control_characters(self):
        self.write("odd.fbx", b.fbx(meshes=[b.cube("A%\n::error::x", face_materials=[0, 0, 0, 1, 1, 1])]))
        lines = self.run_cli("--format", "github", self.folder)[1].splitlines()
        self.assertEqual(sum(line.startswith("::error ") for line in lines), 2)
        self.assertTrue(any("%25%0A" in line for line in lines))

    def test_sarif(self):
        report = json.loads(self.run_cli("--format", "sarif", self.folder)[1])
        run = report["runs"][0]
        self.assertEqual(report["version"], "2.1.0")
        self.assertEqual([r["ruleId"] for r in run["results"]], ["RBX103"])
        self.assertIn("RBX103", [r["id"] for r in run["tool"]["driver"]["rules"]])
        uri = run["results"][0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"]
        self.assertNotIn("\\", uri)

    def test_parallel_and_serial_runs_give_the_same_report(self):
        for k in range(12):
            self.write("many/%02d.glb" % k, b.glb(meshes=[b.cube("M%d" % k, face_materials=[0, 0, 0, 1, 1, 1])]))
        self.assertEqual(self.run_cli("--jobs", 1, self.folder), self.run_cli("--jobs", 2, self.folder))


class HostileNameTests(CliCase):
    def test_a_mesh_name_cannot_forge_a_line_of_the_text_report(self):
        self.write("odd.fbx", b.fbx(meshes=[b.cube("A\n::error::x", face_materials=[0, 0, 0, 1, 1, 1])]))
        self.assertFalse(any(line.startswith("::") for line in self.run_cli(self.folder)[1].splitlines()))

    def test_a_name_the_console_cannot_encode_does_not_crash(self):
        self.write("odd.fbx", b.fbx(meshes=[b.cube("\u5200", face_materials=[0, 0, 0, 1, 1, 1])]))
        done = subprocess.run([sys.executable, "-m", "rbx_asset_lint", str(self.folder)], capture_output=True,
                              env={**os.environ, "PYTHONIOENCODING": "cp1252"}, timeout=60)
        self.assertEqual((done.returncode, done.stderr), (1, b""))
        self.assertIn(b"u5200", done.stdout)


class InformationTests(CliCase):
    def test_version(self):
        self.assertIn(__version__, self.run_cli("--version")[1])

    def test_list_rules_shows_every_rule(self):
        out = self.run_cli("--list-rules")[1]
        self.assertIn("RBX001", out)
        self.assertIn("RBX402", out)


if __name__ == "__main__":
    unittest.main()
