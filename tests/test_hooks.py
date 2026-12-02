import os
import shutil
import subprocess
import unittest
from importlib import resources

from gitcat.core.registry import Registry
from gitcat.server import AgentServer
from tests.helpers import GitTestCase
from tests.test_server import wait_for

HOOK = str(resources.files("gitcat") / "hooks" / "gitcat.sh")
CAN_RUN = os.name != "nt" and shutil.which("bash") and shutil.which("curl")


@unittest.skipUnless(CAN_RUN, "нужны bash и curl (Linux/macOS)")
class BashHookTests(GitTestCase):
    def setUp(self):
        super().setUp()
        os.environ["GITCAT_HOME"] = str(self.tmp / "data")

    def run_bash(self, script):
        return subprocess.run(["bash", "-c", f'. "{HOOK}"; {script}'], capture_output=True,
                              text=True, timeout=20, env=dict(os.environ))

    def test_silent_when_agent_is_not_running(self):
        repo = self.make_repo()
        res = self.run_bash(f'cd "{repo}"; __gitcat_report; __gitcat_report')
        self.assertEqual((res.returncode, res.stdout, res.stderr), (0, "", ""))

    def test_reports_folder_changes_only(self):
        repo = self.make_repo("проект")
        sub = repo / "sub"
        sub.mkdir()
        registry = Registry()
        with AgentServer(registry) as server:
            res = self.run_bash(
                f'cd "{repo}"; __gitcat_report; __gitcat_report; '   # второй вызов: папка та же
                f'cd "{sub}"; __gitcat_report; sleep 1')
            self.assertEqual((res.returncode, res.stdout, res.stderr), (0, "", ""))
            self.assertTrue(wait_for(lambda: server.hits == 2), f"hits={server.hits}")
            self.assertEqual(registry.active().root.resolve(), repo.resolve())

    def test_prompt_command_installed_once(self):
        res = self.run_bash(f'. "{HOOK}"; echo "$PROMPT_COMMAND"')
        self.assertEqual(res.stdout.strip().count("__gitcat_report"), 1)
