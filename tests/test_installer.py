from pathlib import Path

from gitcat import installer
from gitcat.installer import END, START, Target, make_block
from gitcat.paths import hooks_dir
from tests.helpers import GitTestCase

BASHRC = "export A=1\nalias ll='ls -l'\n"


class InstallerTests(GitTestCase):
    def setUp(self):
        super().setUp()
        import os
        os.environ["GITCAT_HOME"] = str(self.tmp / "data")
        self.rc = self.tmp / "home" / ".bashrc"
        self.target = Target("sh", self.rc, "bash")

    def test_install_is_idempotent_and_uninstall_restores(self):
        self.rc.write_text(BASHRC, encoding="utf-8")
        report = installer.install([self.target])
        self.assertTrue(report.outcomes[0].changed)
        text = self.rc.read_text(encoding="utf-8")
        self.assertTrue(text.startswith(BASHRC))                 # чужие строки не тронуты
        self.assertEqual(text.count(START), 1)
        self.assertTrue((hooks_dir() / "gitcat.sh").exists())
        self.assertTrue((hooks_dir() / "gitcat.ps1").exists())
        self.assertTrue(self.rc.with_name(".bashrc.gitcat-backup").exists())

        self.assertFalse(installer.install([self.target]).outcomes[0].changed)   # повторно: без изменений
        self.assertEqual(self.rc.read_text(encoding="utf-8").count(START), 1)

        installer.uninstall([self.target])
        self.assertEqual(self.rc.read_text(encoding="utf-8"), BASHRC)
        self.assertFalse(hooks_dir().exists())

    def test_creates_missing_profile_and_removes_cleanly(self):
        installer.install([self.target])
        self.assertIn(START, self.rc.read_text(encoding="utf-8"))
        installer.uninstall([self.target])
        self.assertEqual(self.rc.read_text(encoding="utf-8"), "")

    def test_uninstall_without_profile_is_harmless(self):
        report = installer.uninstall([self.target])
        self.assertFalse(report.outcomes[0].changed)

    def test_non_utf8_bytes_survive(self):
        self.rc.parent.mkdir(parents=True, exist_ok=True)
        self.rc.write_bytes(b"# \xff\xfe legacy\n")
        installer.install([self.target])
        installer.uninstall([self.target])
        self.assertEqual(self.rc.read_bytes(), b"# \xff\xfe legacy\n")

    def test_sh_block_quotes_paths_with_spaces(self):
        block = make_block("sh", Path("/home/user name/gitcat/hooks/gitcat.sh"))
        self.assertIn("'/home/user name/gitcat/hooks/gitcat.sh'", block)
        self.assertTrue(block.startswith(START) and block.endswith(END))

    def test_ps_block_uses_env_var_for_default_location(self):
        import os
        local = self.tmp / "Local"
        os.environ["LOCALAPPDATA"] = str(local)
        block = make_block("ps", local / "gitcat" / "hooks" / "gitcat.ps1")
        self.assertIn("$env:LOCALAPPDATA", block)
        self.assertNotIn(str(local), block)                      # в профиле только ASCII-ссылка

    def test_ps_block_escapes_single_quotes_in_custom_path(self):
        block = make_block("ps", Path("/odd'dir/gitcat.ps1"))
        self.assertIn("''", block)

    def test_new_powershell_profile_gets_bom_and_crlf_is_preserved(self):
        ps = self.tmp / "profile.ps1"
        installer.apply_block(ps, "ps", self.tmp / "hooks" / "gitcat.ps1")
        self.assertTrue(ps.read_bytes().startswith(b"\xef\xbb\xbf"))

        crlf = self.tmp / "crlf.ps1"
        crlf.write_bytes(b"Write-Host hi\r\n")
        installer.apply_block(crlf, "ps", self.tmp / "hooks" / "gitcat.ps1")
        self.assertNotIn(b"\n", crlf.read_bytes().replace(b"\r\n", b""))   # нет «голых» LF
        installer.strip_block(crlf)
        self.assertEqual(crlf.read_bytes(), b"Write-Host hi\r\n")
