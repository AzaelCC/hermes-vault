"""Markdown memory for Hermes with per-turn Git history."""

import json
import logging
import os
import subprocess
import sys
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from hermes_constants import get_hermes_home

logger = logging.getLogger(__name__)
SKILL_DIR = Path(__file__).resolve().parent / "skills" / "vault"
TOOL_DESCRIPTION = "Get the configured Markdown vault path, time zone, and current date."


def _vault_path(ctx):
    setting = ctx.get_config("vault_path")
    if not setting:
        return None
    home = get_hermes_home().resolve()
    vault = (home / Path(setting).expanduser()).resolve()
    if home.is_relative_to(vault) or vault.is_relative_to((home / "vault").resolve()):
        raise ValueError("vault_path cannot contain Hermes home or overlap its protected vault directory")
    if not vault.is_dir():
        raise ValueError("vault_path must point to an existing directory")
    return vault


def _git(vault, *args, input_bytes=None):
    # Inherited Git directory/index settings must never redirect a vault command.
    env = {key: val for key, val in os.environ.items() if not key.startswith("GIT_")}
    env.update(
        GIT_AUTHOR_NAME="Hermes",
        GIT_AUTHOR_EMAIL="hermes@localhost",
        GIT_COMMITTER_NAME="Hermes",
        GIT_COMMITTER_EMAIL="hermes@localhost",
    )
    return subprocess.run(
        ["git", "-c", "core.hooksPath=/dev/null", "-C", str(vault), *args],
        input=input_bytes, capture_output=True, check=True, timeout=20, env=env,
    ).stdout


def _build_index(vault, index_script):
    subprocess.run(
        [sys.executable, str(index_script), str(vault)], cwd=vault,
        capture_output=True, check=True, timeout=20,
    )


def _stage(vault, index_script):
    if not index_script.is_file():
        logger.warning("Vault commit: index script missing at %s", index_script)
        _git(vault, "add", "--all", "--", ".")
        return

    _build_index(vault, index_script)
    for _ in range(3):
        _git(vault, "add", "--all", "--", ".")
        # Rebuild from the worktree and check that it still matches the staged
        # files. An edit during either build may need another pass.
        _build_index(vault, index_script)
        status = _git(
            vault, "status", "--porcelain=v1", "-z", "--no-renames",
            "--untracked-files=all", "--", ".", ":(exclude)index.md",
        )
        if all(entry[1:2] == b" " for entry in status.split(b"\0") if entry):
            # Only stage index.md now so later edits remain pending for another hook.
            _git(vault, "add", "--", "index.md")
            return
    raise RuntimeError("vault changed while generating index.md; retrying on the next turn")


def _commit(vault, index_script, message):
    import fcntl  # flock also serializes commits across processes.

    # Lock the directory inode so every process agrees even before Git exists.
    fd = os.open(vault, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if not (vault / ".git").exists():
            _git(vault, "init", "--quiet")
        root = os.fsdecode(_git(vault, "rev-parse", "--show-toplevel").removesuffix(b"\n"))
        if Path(root).resolve() != vault:
            raise RuntimeError(f"the Git root is outside the vault: {root}")
        if not _git(vault, "status", "--porcelain", "--untracked-files=normal"):
            return
        _stage(vault, index_script)
        if _git(vault, "diff", "--cached", "--name-only", "-z"):
            _git(vault, "commit", "--no-gpg-sign", "--cleanup=verbatim", "--file=-",
                 input_bytes=message.encode("utf-8"))
    finally:
        os.close(fd)


def _request_text(message):
    if isinstance(message, list):
        return "\n".join(
            part["text"] for part in message
            if isinstance(part, dict) and part.get("type") == "text"
            and isinstance(part.get("text"), str)
        )
    return message or ""


def register(ctx):
    # A completed post hook already checked the tree. Its matching end hook must
    # neither scoop up new writes from other turns nor retry a failed commit.
    attempted = deque(maxlen=1024)
    attempts_lock = Lock()

    def vault_info(args, **kwargs):
        try:
            vault = _vault_path(ctx)
            if vault is None:
                raise ValueError("Set plugins.entries.hermes-vault.settings.vault_path in config.yaml")
            zone = ctx.get_config("timezone", default="UTC")
            clock = timezone.utc if zone == "UTC" else ZoneInfo(zone)
        except (OSError, ValueError, TypeError, ZoneInfoNotFoundError) as exc:
            return json.dumps({"error": str(exc)})
        return json.dumps({
            "vault_path": str(vault), "timezone": zone,
            "today": datetime.now(clock).date().isoformat(),
        })

    def commit_turn(*, hook, session_id, platform, user_message=None):
        try:
            # Hermes carries the bound profile and cron context onto hook workers.
            # Resolve these settings during the callback and do all work there.
            vault = _vault_path(ctx)
            if vault is None:
                return
            index_setting = ctx.get_config("index_script")
            index_script = (get_hermes_home() / Path(index_setting).expanduser() if index_setting
                            else SKILL_DIR / "scripts" / "build_index.py")
            cron = ctx.current_cron_execution()
            request = _request_text(user_message)
            first_line = request.strip().partition("\n")[0].strip()
            if hook == "on_session_end":
                subject = f"Did not finish: {cron.job_name}" if cron else f"Turn did not finish ({session_id})"
            elif cron:
                subject = cron.job_name
            else:
                subject = first_line or "Update vault"
            message = f"{subject.splitlines()[0][:72].rstrip()}\n\n"
            if request:
                message += f"{request}\n\n"
            if cron:
                message += f"Cron job: {cron.job_name} ({cron.job_id})\n"
            message += f"Session: {session_id}\nPlatform: {platform or 'unknown'}\n"
            _commit(vault, index_script, message)
        except subprocess.CalledProcessError as exc:
            detail = exc.stderr.decode(errors="replace").strip() if exc.stderr else "no stderr"
            logger.error("Vault commit failed in %s for session %s (%s, exit %s): %s",
                         hook, session_id, Path(exc.cmd[0]).name, exc.returncode, detail)
        except Exception as exc:
            logger.error("Vault commit failed in %s for session %s: %s", hook, session_id, exc)

    def post_llm_call(*, session_id=None, platform=None, user_message=None, turn_id=None, **kwargs):
        if turn_id:
            with attempts_lock:
                attempted.append((session_id, turn_id))
        commit_turn(hook="post_llm_call", session_id=session_id, platform=platform,
                    user_message=user_message)

    def on_session_end(*, session_id=None, platform=None, turn_id=None, **kwargs):
        with attempts_lock:
            key = (session_id, turn_id)
            if key in attempted:
                attempted.remove(key)
                return
        commit_turn(hook="on_session_end", session_id=session_id, platform=platform)

    ctx.register_hook("post_llm_call", post_llm_call)
    ctx.register_hook("on_session_end", on_session_end)
    ctx.register_skill("vault", SKILL_DIR / "SKILL.md",
                       description="Save, find, or update long-term memory in the user's Markdown vault.")
    ctx.register_tool(
        name="vault_info", toolset="hermes-vault", handler=vault_info,
        schema={"name": "vault_info", "description": TOOL_DESCRIPTION,
                "parameters": {"type": "object", "properties": {}, "additionalProperties": False}},
    )
