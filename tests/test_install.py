"""Installation tests use temporary fake homes and never touch real skills."""

from contextlib import redirect_stderr, redirect_stdout
import importlib.util
import io
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    "ui_polish_install", Path(__file__).resolve().parents[1] / "install.py"
)
installer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(installer)


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source = self.root / "source"
        self.home = self.root / "home"
        self.source.mkdir()
        self.home.mkdir()
        (self.source / "SKILL.md").write_text("name: japanese-ui-polish\n", encoding="utf-8")
        for directory in ("scripts", "references", "agents", "empty"):
            (self.source / directory).mkdir()
        (self.source / "scripts" / "inspect.js").write_text("// original\n", encoding="utf-8")
        (self.source / "references" / "reference.md").write_text("reference\n", encoding="utf-8")
        (self.source / "agents" / "openai.yaml").write_text("interface: {}\n", encoding="utf-8")
        self.addCleanup(patch.stopall)
        patch.object(installer, "SOURCE_DIR", self.source).start()
        patch.object(installer.Path, "home", return_value=self.home).start()

    def run_install(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            status = installer.main(list(args))
        return status, out.getvalue(), err.getvalue()

    def destination(self, engine, base=None):
        return (base or self.home) / installer.ENGINES[engine] / "skills" / installer.SKILL_NAME

    def make_symlink(self, link, target, directory=False):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"symlinks are unavailable: {exc}")

    def run_cli_with_legacy_encoding(self, project):
        repository = self.root / "cli-repository"
        repository.mkdir()
        shutil.copyfile(installer.__file__, repository / "install.py")
        shutil.copytree(
            self.source, repository / "skills" / installer.SKILL_NAME
        )
        environment = os.environ.copy()
        environment["PYTHONIOENCODING"] = "cp1252"
        return subprocess.run(
            [
                sys.executable, str(repository / "install.py"), "both",
                "--project", str(project),
            ],
            env=environment,
            capture_output=True,
            check=False,
        )

    def test_cli_unicode_project_path_uses_utf8_with_legacy_stdout(self):
        project = self.root / "日本語プロジェクト_😀"
        project.mkdir()
        result = self.run_cli_with_legacy_encoding(project)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8"))
        self.assertEqual(result.stderr, b"")
        output = result.stdout.decode("utf-8")
        self.assertEqual(output.count("Installed:"), 2)
        self.assertIn(str(project), output)
        for engine in installer.ENGINES:
            self.assertTrue(
                installer.same_tree(self.source, self.destination(engine, project))
            )
        self.assertEqual(list(self.home.iterdir()), [])

    def test_cli_unicode_error_path_uses_utf8_with_legacy_stderr(self):
        missing = self.root / "存在しないプロジェクト_😀"
        result = self.run_cli_with_legacy_encoding(missing)
        self.assertEqual(result.returncode, 1)
        error = result.stderr.decode("utf-8")
        self.assertIn("does not exist", error)
        self.assertIn(str(missing), error)
        self.assertNotIn("UnicodeEncodeError", error)
        self.assertFalse(missing.exists())
        self.assertEqual(list(self.home.iterdir()), [])

    def test_user_install_copies_entire_skill(self):
        status, out, err = self.run_install("codex")
        self.assertEqual((status, err), (0, ""))
        self.assertIn("Installed:", out)
        dest = self.destination("codex")
        self.assertTrue(installer.same_tree(self.source, dest))
        self.assertTrue((dest / "empty").is_dir())
        self.assertFalse((self.home / ".claude").exists())

    def test_both_with_one_already_installed(self):
        self.assertEqual(self.run_install("codex")[0], 0)
        status, out, err = self.run_install("both")
        self.assertEqual((status, err), (0, ""))
        self.assertIn("Unchanged:", out)
        self.assertIn("Installed:", out)
        self.assertTrue(installer.same_tree(self.source, self.destination("claude")))

    def test_repeated_install_is_idempotent(self):
        self.assertEqual(self.run_install("both")[0], 0)
        marker = self.destination("codex") / "SKILL.md"
        before = marker.stat().st_mtime_ns
        status, out, _ = self.run_install("both")
        self.assertEqual(status, 0)
        self.assertEqual(out.count("Unchanged:"), 2)
        self.assertEqual(marker.stat().st_mtime_ns, before)
        self.assertFalse((self.home / ".agents" / "skill-backups").exists())
        self.assertFalse((self.home / ".claude" / "skill-backups").exists())

    def test_update_preserves_complete_backup_outside_skill_discovery(self):
        self.assertEqual(self.run_install("claude")[0], 0)
        dest = self.destination("claude")
        (dest / "local-notes.txt").write_text("keep me", encoding="utf-8")
        (self.source / "SKILL.md").write_text("new skill\n", encoding="utf-8")
        status, out, err = self.run_install("claude")
        self.assertEqual((status, err), (0, ""))
        self.assertIn("Backup:", out)
        backups = list((self.home / ".claude" / "skill-backups").iterdir())
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "local-notes.txt").read_text(), "keep me")
        self.assertEqual((backups[0] / "SKILL.md").read_text(), "name: japanese-ui-polish\n")
        self.assertEqual(list(dest.parent.iterdir()), [dest])
        self.assertTrue(installer.same_tree(self.source, dest))

    def test_project_install_only_touches_selected_project(self):
        project = self.root / "project"
        project.mkdir()
        status, _, err = self.run_install("both", "--project", str(project))
        self.assertEqual((status, err), (0, ""))
        self.assertTrue(installer.same_tree(self.source, self.destination("codex", project)))
        self.assertTrue(installer.same_tree(self.source, self.destination("claude", project)))
        self.assertEqual(list(self.home.iterdir()), [])

    def test_invalid_project_writes_nothing(self):
        missing = self.root / "missing"
        status, _, err = self.run_install("both", "--project", str(missing))
        self.assertEqual(status, 1)
        self.assertIn("does not exist", err)
        self.assertFalse(missing.exists())
        self.assertEqual(list(self.home.iterdir()), [])

    def test_dry_run_does_not_create_directories(self):
        status, out, err = self.run_install("both", "--dry-run")
        self.assertEqual((status, err), (0, ""))
        self.assertEqual(out.count("Would install:"), 2)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_dry_run_update_does_not_move_old_skill(self):
        self.assertEqual(self.run_install("codex")[0], 0)
        (self.source / "SKILL.md").write_text("new\n", encoding="utf-8")
        status, out, _ = self.run_install("codex", "--dry-run")
        self.assertEqual(status, 0)
        self.assertIn("Would back up:", out)
        self.assertEqual((self.destination("codex") / "SKILL.md").read_text(), "name: japanese-ui-polish\n")
        self.assertFalse((self.home / ".agents" / "skill-backups").exists())

    def test_missing_source_is_clear(self):
        with patch.object(installer, "SOURCE_DIR", self.root / "not-here"):
            status, _, err = self.run_install("codex")
        self.assertEqual(status, 1)
        self.assertIn("source skill is missing", err)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_source_symlink_is_refused(self):
        self.make_symlink(self.source / "external", self.home, directory=True)
        status, _, err = self.run_install("codex")
        self.assertEqual(status, 1)
        self.assertIn("source contains a symlink", err)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_source_directory_symlink_is_refused(self):
        linked_source = self.root / "linked-source"
        self.make_symlink(linked_source, self.source, directory=True)
        with patch.object(installer, "SOURCE_DIR", linked_source):
            status, _, err = self.run_install("codex")
        self.assertEqual(status, 1)
        self.assertIn("source must not be a symlink", err)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_source_parent_symlink_is_refused(self):
        linked_parent = self.root / "linked-parent"
        self.make_symlink(linked_parent, self.root, directory=True)
        with patch.object(installer, "SOURCE_DIR", linked_parent / "source"):
            status, _, err = self.run_install("codex")
        self.assertEqual(status, 1)
        self.assertIn("source must not be a symlink", err)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_destination_symlink_is_refused(self):
        dest = self.destination("codex")
        dest.parent.mkdir(parents=True)
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        self.make_symlink(dest, elsewhere, directory=True)
        status, _, err = self.run_install("codex")
        self.assertEqual(status, 1)
        self.assertIn("must not be a symlink", err)
        self.assertTrue(dest.is_symlink())
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_parent_symlink_is_refused_before_installing_either(self):
        elsewhere = self.root / "elsewhere"
        elsewhere.mkdir()
        self.make_symlink(self.home / ".claude", elsewhere, directory=True)
        status, _, err = self.run_install("both")
        self.assertEqual(status, 1)
        self.assertIn("must not be a symlink", err)
        self.assertFalse((self.home / ".agents").exists())
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_failed_copy_leaves_old_installation_intact(self):
        self.assertEqual(self.run_install("codex")[0], 0)
        (self.source / "SKILL.md").write_text("new\n", encoding="utf-8")
        with patch.object(installer.shutil, "copytree", side_effect=OSError("disk full")):
            status, _, err = self.run_install("codex")
        self.assertEqual(status, 1)
        self.assertIn("disk full", err)
        self.assertEqual((self.destination("codex") / "SKILL.md").read_text(), "name: japanese-ui-polish\n")
        self.assertEqual(list(self.destination("codex").parent.iterdir()), [self.destination("codex")])

    def test_failed_replacement_restores_old_installation(self):
        self.assertEqual(self.run_install("codex")[0], 0)
        (self.source / "SKILL.md").write_text("new\n", encoding="utf-8")
        real_rename = Path.rename

        def fail_new_payload(path, target):
            if path.parent.name.startswith(".ui-polish-install-"):
                raise OSError("replacement blocked")
            return real_rename(path, target)

        with patch.object(Path, "rename", fail_new_payload):
            status, _, err = self.run_install("codex")
        self.assertEqual(status, 1)
        self.assertIn("replacement blocked", err)
        self.assertEqual((self.destination("codex") / "SKILL.md").read_text(), "name: japanese-ui-polish\n")
        self.assertEqual(list((self.home / ".agents" / "skill-backups").iterdir()), [])
        self.assertEqual(list(self.destination("codex").parent.iterdir()), [self.destination("codex")])


if __name__ == "__main__":
    unittest.main()
