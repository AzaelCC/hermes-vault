"""Run with the Hermes Python interpreter against a synthetic or exported vault."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


PLUGIN = Path(__file__).resolve().parents[1]
TEMP_ROOT = tempfile.gettempdir()


def git(vault, *args):
    return subprocess.run(
        ["git", "-C", str(vault), *args],
        check=True, capture_output=True, text=True,
    ).stdout.strip()


def response(*, call_tool=False):
    tool_calls = None
    if call_tool:
        tool_calls = [SimpleNamespace(
            id="fixture-tool", type="function",
            function=SimpleNamespace(name="terminal", arguments="{}"),
        )]
    message = SimpleNamespace(content=None if call_tool else "Done.", tool_calls=tool_calls)
    choice = SimpleNamespace(message=message, finish_reason="tool_calls" if call_tool else "stop")
    return SimpleNamespace(choices=[choice], model="test/model", usage=None)


class VaultCommitAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.scratch = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix="vault-commit-test-")))
        exported = os.environ.get("HERMES_VAULT_TEST_FIXTURE")
        if exported:
            cls.fixture = Path(exported).resolve()
            return
        cls.fixture = cls.scratch / "fixture"
        (cls.fixture / "topics").mkdir(parents=True)
        (cls.fixture / "sources").mkdir()
        (cls.fixture / "topics/reading.md").write_text(
            "---\ntitle: Reading\ntype: topic\nsources: []\n---\n\n# Reading\n", encoding="utf-8",
        )
        (cls.fixture / "log.md").write_text("# Vault Log\n", encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        from hermes_logging import drain_log_queue

        drain_log_queue()

    def setUp(self):
        self.addCleanup(setattr, tempfile, "tempdir", TEMP_ROOT)
        scratch = self.scratch / self._testMethodName
        scratch.mkdir()
        self.home = scratch / "home"
        self.vault = scratch / "vault"
        shutil.copytree(self.fixture, self.vault, ignore=shutil.ignore_patterns(".git"))
        self.enterContext(patch.dict(os.environ, {"HERMES_HOME": str(self.home)}))
        package = self.home / "plugins/hermes-vault"
        shutil.copytree(PLUGIN, package, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns(".git", "tests", "__pycache__"))
        self.scripts = package / "skills/vault/scripts"
        (self.home / "config.yaml").write_text(
            "plugins:\n  enabled: [hermes-vault]\n"
            "  entries:\n    hermes-vault:\n      settings:\n"
            f"        vault_path: {self.vault}\n        timezone: America/New_York\n",
            encoding="utf-8",
        )
        from hermes_cli.plugins import discover_plugins, get_plugin_manager

        discover_plugins()
        self.assertTrue(get_plugin_manager().has_hook("post_llm_call"))
        self.assertTrue(get_plugin_manager().has_hook("on_session_end"))

    def index(self, *args):
        subprocess.run([sys.executable, str(self.scripts / "build_index.py"), str(self.vault), *args],
                       capture_output=True, check=True)

    def baseline(self):
        self.index()
        git(self.vault, "init", "--quiet")
        git(self.vault, "config", "user.name", "Fixture")
        git(self.vault, "config", "user.email", "fixture@localhost")
        git(self.vault, "add", "--all", "--", ".")
        git(self.vault, "commit", "--quiet", "-m", "Fixture baseline")

    def agent(self, session, *, tool=False, platform="discord"):
        from run_agent import AIAgent

        definitions = [{"type": "function", "function": {
            "name": "terminal", "description": "Fixture tool",
            "parameters": {"type": "object", "properties": {}},
        }}] if tool else []
        with (
            patch("tools.schemas.get_tool_definitions", return_value=definitions),
            patch("tools.schemas.check_toolset_requirements", return_value={}),
            patch("agent.process_bootstrap.OpenAI"),
        ):
            agent = AIAgent(
                api_key="test-key", base_url="https://openrouter.ai/api/v1/", model="test/model",
                session_id=session, platform=platform, quiet_mode=True, skip_context_files=True,
                skip_memory=True, skip_background_review=True,
            )
        self.addCleanup(agent.close)
        agent._cached_system_prompt = "Fixture instructions."
        agent.compression_enabled = False
        agent.client = MagicMock()
        responses = [response(call_tool=True)] if tool else []
        agent.client.chat.completions.create.side_effect = responses + [response()]
        return agent

    def run_turn(self, agent, request, edit=None, *, interrupt=False, cron_job=None):
        from agent import turn_finalizer

        def tool(*args, **kwargs):
            edit()
            if interrupt:
                agent.interrupt("fixture interrupt")
            return '{"ok": true}'

        with (
            patch("tools.calls.handle_function_call", side_effect=tool),
            patch.object(turn_finalizer, "_invoke_hook_safely",
                         wraps=turn_finalizer._invoke_hook_safely) as hook,
        ):
            if cron_job:
                from cron.scheduler import _run_agent_with_watchdog

                result = _run_agent_with_watchdog(
                    agent, request, cron_job, cron_job["id"], cron_job["name"], "fixture-task", None,
                )
            else:
                result = agent.run_conversation(request)
        fired = [call.args[0] for call in hook.call_args_list]
        self.assertIn("on_session_end", fired)
        self.assertEqual(fired.count("post_llm_call"), 0 if interrupt else 1)
        self.assertEqual(bool(result.get("interrupted")), interrupt)
        if not interrupt:
            self.assertTrue(result.get("completed"), result.get("turn_exit_reason"))

    def add_source(self, name):
        page = self.vault / f"sources/{name}.md"
        page.write_text(f"---\ntitle: {name}\ntype: source\n---\n\nhttps://example.org/\n",
                        encoding="utf-8")

    def test_bundled_skill_references_and_settings(self):
        from tools.registry import registry
        from tools.skills_tool import skills_list, skill_view

        name = "hermes-vault:vault"
        self.assertIn(name, [skill["name"] for skill in json.loads(skills_list())["skills"]])
        skill = json.loads(skill_view(name))
        self.assertTrue(skill["success"], skill.get("error"))
        self.assertEqual(Path(skill["skill_dir"]) / "scripts", self.scripts)
        for reference in ("editing", "images", "ingestion", "page-types", "recall"):
            file = f"references/{reference}.md"
            self.assertIn(file, skill["linked_files"]["references"])
            self.assertTrue(json.loads(skill_view(name, file_path=file))["success"])
        info = json.loads(registry.dispatch("vault_info", {}))
        self.assertEqual(Path(info["vault_path"]), self.vault)
        self.assertEqual(info["timezone"], "America/New_York")
        written = subprocess.check_output(
            [sys.executable, str(self.scripts / "append_log.py"), "--timezone", info["timezone"],
             str(self.vault), "Example user", "Added a source."], text=True,
        )
        self.assertEqual(written.strip(), f"[{info['today']}] Example user: Added a source.")

    def test_01_changed_turn_and_undo(self):
        self.baseline()
        before = git(self.vault, "rev-parse", "HEAD^{tree}")
        topic = sorted((self.vault / "topics").glob("*.md"))[0]

        def edit():
            self.add_source("fixture-link")
            source = self.vault / "sources/fixture-link.md"
            source.write_text(source.read_text(encoding="utf-8"), encoding="utf-8-sig")
            with topic.open("a", encoding="utf-8") as file:
                file.write("\n[[sources/fixture-link.md]]\n")
            subprocess.run(
                [sys.executable, str(self.scripts / "append_log.py"), str(self.vault), "Hermes",
                 "Saved the fixture link."], capture_output=True, check=True,
            )

        subject = "Save this fixture link"
        request = f"{subject}\nhttps://example.org/"
        self.run_turn(self.agent("fixture-save", tool=True), request, edit)
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "2")
        self.assertEqual(set(git(self.vault, "diff-tree", "--no-commit-id", "--name-only", "-r", "HEAD").splitlines()),
                         {"sources/fixture-link.md", str(topic.relative_to(self.vault)), "log.md", "index.md"})
        self.assertEqual(git(self.vault, "log", "-1", "--format=%s"), subject)
        body = git(self.vault, "log", "-1", "--format=%b")
        self.assertIn(request, body)
        self.assertIn("Session: fixture-save\nPlatform: discord", body)
        self.assertEqual(git(self.vault, "log", "-1", "--format=%cn <%ce>"), "Hermes <hermes@localhost>")
        self.assertIn("[[sources/fixture-link.md|fixture-link]]", git(self.vault, "show", "HEAD:index.md"))
        self.index("--check")
        git(self.vault, "revert", "--no-edit", "HEAD")
        self.assertEqual(git(self.vault, "rev-parse", "HEAD^{tree}"), before)
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")
        self.index("--check")

    def test_02_read_only_turn(self):
        self.baseline()
        self.run_turn(self.agent("fixture-read"), "What is in the vault?")
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "1")

    def test_03_interrupted_turn(self):
        self.baseline()
        self.run_turn(self.agent("fixture-interrupt", tool=True), "Save and interrupt",
                      lambda: self.add_source("fixture-interrupted"), interrupt=True)
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "2")
        self.assertEqual(git(self.vault, "log", "-1", "--format=%s"),
                         "Turn did not finish (fixture-interrupt)")
        self.index("--check")

    def test_04_concurrent_hook_workers(self):
        from hermes_cli.lifecycle import invoke_hook

        self.baseline()
        barrier = Barrier(2, timeout=10)

        def finish(number):
            self.add_source(f"fixture-concurrent-{number}")
            barrier.wait()
            payload = {"session_id": f"session-{number}", "turn_id": f"turn-{number}", "platform": "discord"}
            invoke_hook("post_llm_call", user_message=f"Concurrent request {number}", **payload)
            invoke_hook("on_session_end", completed=True, **payload)

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(finish, (1, 2)))
        # Both writes precede the first hook's snapshot, so the turns can share that commit.
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "2")
        tracked = git(self.vault, "ls-files", "--", "sources/fixture-concurrent-*").splitlines()
        self.assertEqual(tracked, ["sources/fixture-concurrent-1.md", "sources/fixture-concurrent-2.md"])
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")
        self.index("--check")

    def test_05_cron_execution(self):
        from cron.execution_identity import enter_cron_execution, exit_cron_execution

        self.baseline()
        job = {"id": "fixture-job", "name": "Refresh fixture sources"}
        token = enter_cron_execution(job, "fixture-execution", {
            "source": "builtin", "scheduled_instant": "2025-01-15T09:00:00+00:00",
        })
        try:
            self.run_turn(self.agent("fixture-cron", platform="cron", tool=True), "A different job prompt",
                          lambda: self.add_source("fixture-cron"), cron_job=job)
        finally:
            exit_cron_execution(token)
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "2")
        self.assertEqual(git(self.vault, "log", "-1", "--format=%s"), job["name"])
        self.assertIn("Cron job: Refresh fixture sources (fixture-job)", git(self.vault, "log", "-1", "--format=%b"))

    def test_06_fresh_repository(self):
        self.assertFalse((self.vault / ".git").exists())
        self.run_turn(self.agent("fixture-fresh", tool=True), "Save in a fresh repository",
                      lambda: self.add_source("fixture-fresh"))
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "1")
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")
        self.index("--check")

    def test_edit_arriving_during_index_generation(self):
        self.baseline()
        builder = self.scripts / "build_index.py"
        builder.rename(self.scripts / "original_builder.py")
        builder.write_text(
            "import subprocess\n"
            "import sys\n"
            "from pathlib import Path\n"
            "from original_builder import main\n"
            "result = main(sys.argv[1:])\n"
            "if len(sys.argv) == 2:\n"
            "    late = Path(sys.argv[1]) / 'sources/fixture-late.md'\n"
            "    staged = subprocess.check_output(['git', 'diff', '--cached', '--name-only'])\n"
            "    if b'sources/fixture-initial.md' in staged and not late.exists():\n"
            "        late.write_text('# Late source\\n', encoding='utf-8')\n"
            "sys.exit(result)\n",
            encoding="utf-8",
        )
        self.run_turn(self.agent("fixture-late-edit", tool=True), "Save while another edit arrives",
                      lambda: self.add_source("fixture-initial"))
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "2")
        self.assertIn("sources/fixture-late.md", git(self.vault, "show", "HEAD:index.md"))
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")
        self.index("--check")

    def test_failure_keeps_edits_for_next_turn(self):
        self.baseline()
        builder = self.scripts / "build_index.py"
        original = builder.read_bytes()
        builder.write_text("raise SystemExit('fixture index error')\n", encoding="utf-8")
        with self.assertLogs(level="ERROR") as logs:
            self.run_turn(self.agent("fixture-error", tool=True), "Save through an index failure",
                          lambda: self.add_source("fixture-retry"))
        self.assertTrue(any("Vault commit failed in post_llm_call" in entry for entry in logs.output))
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "1")
        self.assertTrue((self.vault / "sources/fixture-retry.md").is_file())
        builder.write_bytes(original)
        self.run_turn(self.agent("fixture-recovered"), "Retry pending edits")
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "2")
        self.index("--check")

    def test_git_failure_keeps_edits_for_next_turn(self):
        self.baseline()
        lock = self.vault / ".git/index.lock"
        lock.touch()
        with self.assertLogs(level="ERROR") as logs:
            self.run_turn(self.agent("fixture-git-error", tool=True), "Save through a Git failure",
                          lambda: self.add_source("fixture-git-retry"))
        self.assertTrue(any("index.lock" in entry for entry in logs.output))
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "1")
        self.assertTrue((self.vault / "sources/fixture-git-retry.md").is_file())
        lock.unlink()
        self.run_turn(self.agent("fixture-git-recovered"), "Retry pending edits")
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "2")
        self.index("--check")

    def test_missing_index_script_warns_and_commits(self):
        self.baseline()
        (self.scripts / "build_index.py").unlink()
        with self.assertLogs(level="WARNING") as logs:
            self.run_turn(self.agent("fixture-missing-index", tool=True), "Save without the index script",
                          lambda: self.add_source("fixture-missing-index"))
        self.assertTrue(any("index script missing" in entry for entry in logs.output))
        self.assertEqual(git(self.vault, "rev-list", "--count", "HEAD"), "2")
        self.assertEqual(git(self.vault, "status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
