"""Проверки синхронизации на локальных репозиториях Git."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sync_repos as sync


class CleanupTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        base = Path(directory.name)
        repos = base / "repos"
        repos.mkdir()
        patcher = patch.object(sync, "REPOS_DIR", repos)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.source = base / "source"
        self.target = repos / "group07"
        self.group = {"id": self.target.name, "repository": str(self.source)}
        sync.run_git("init", str(self.source))
        (self.source / ".gitignore").write_text("*.ignored\n")
        (self.source / "lab.md").write_text("First")
        self.commit(self.source)
        sync.sync_repository(self.group)

    def commit(self, repo):
        sync.run_git("-C", str(repo), "add", ".")
        sync.run_git("-C", str(repo), "-c", "user.name=Test",
                     "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false",
                     "commit", "-m", "Lab")

    def test_cleanup_before_pull(self):
        (self.target / "lab.md").write_text("Staged")
        sync.run_git("-C", str(self.target), "add", "lab.md")
        (self.target / "lab.md").write_text("Unstaged")
        (self.target / ".DS_Store").touch()
        (self.target / "drafts").mkdir()
        (self.target / "drafts" / "note.txt").touch()
        (self.target / "local.ignored").write_text("Keep")
        (self.source / "lab.md").write_text("Updated")
        self.commit(self.source)

        self.assertEqual(sync.sync_repository(self.group), "обновлён")
        self.assertEqual((self.target / "lab.md").read_text(), "Updated")
        self.assertFalse((self.target / ".DS_Store").exists())
        self.assertFalse((self.target / "drafts").exists())
        self.assertEqual((self.target / "local.ignored").read_text(), "Keep")
        self.assertEqual(sync.run_git("-C", str(self.target), "status", "--porcelain"), "")

    def test_origin_checked_before_cleanup(self):
        (self.target / "lab.md").write_text("Keep")
        with self.assertRaisesRegex(RuntimeError, "origin"):
            sync.sync_repository({**self.group, "repository": "other"})
        self.assertEqual((self.target / "lab.md").read_text(), "Keep")

    def test_cleanup_keeps_local_commits(self):
        (self.target / "lab.md").write_text("Committed")
        self.commit(self.target)
        head = sync.run_git("-C", str(self.target), "rev-parse", "HEAD")
        (self.target / "lab.md").unlink()
        sync.sync_repository(self.group)
        self.assertEqual(sync.run_git("-C", str(self.target), "rev-parse", "HEAD"), head)
        self.assertEqual((self.target / "lab.md").read_text(), "Committed")


class SyncTests(unittest.TestCase):
    def test_empty_clone_recovers_after_first_push_to_main(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            remote = base / "remote.git"
            source = base / "source"
            repos = base / "repos"
            repos.mkdir()
            sync.run_git("init", "--bare", str(remote))
            sync.run_git("-C", str(remote), "symbolic-ref", "HEAD", "refs/heads/master")
            group = {"id": "group03", "repository": str(remote)}
            with patch.object(sync, "REPOS_DIR", repos):
                sync.sync_repository(group)
                (repos / "group03" / "lab.md").write_text("Untracked")
                sync.run_git("init", str(source))
                sync.run_git("-C", str(source), "symbolic-ref", "HEAD", "refs/heads/main")
                (source / "lab.md").write_text("Solution", encoding="utf-8")
                sync.run_git("-C", str(source), "add", ".")
                sync.run_git("-C", str(source), "-c", "user.name=Test",
                             "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false",
                             "commit", "-m", "First lab")
                sync.run_git("-C", str(source), "push", str(remote), "main")
                # HEAD сервера всё ещё указывает на отсутствующую master.
                sync.sync_repository(group)
                target = repos / "group03"
                self.assertEqual(sync.run_git("-C", str(target), "symbolic-ref", "--short", "HEAD"), "main")
                self.assertEqual((target / "lab.md").read_text(), "Solution")
                self.assertEqual(sync.sync_repository(group), "обновлён")
                # Новый клон также восстанавливается при неверном HEAD сервера.
                sync.sync_repository({**group, "id": "fresh"})
                self.assertTrue((repos / "fresh" / "lab.md").is_file())


if __name__ == "__main__":
    unittest.main()
