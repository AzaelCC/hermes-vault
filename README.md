# Hermes Vault

Give [Hermes Agent](https://github.com/NousResearch/hermes-agent) a Markdown vault for long-term
memory. The bundled skill helps Hermes save links and screenshots, update projects and lists, and
answer from saved material. The plugin rebuilds `index.md` and records local Git history after
turns that edit the vault. The vault can also be opened in Obsidian or any Markdown editor.

## Install and configure

Requires Hermes Agent v1.0.0, Git, and a Unix filesystem that supports `flock`. Run the terminal
and file tools where they can access the same vault and the bundled skill directory.

```sh
hermes plugins install OWNER/hermes-vault --ref COMMIT_SHA
```

Set these entries in the active profile's `config.yaml`. Add to any existing enabled plugin list.

```yaml
plugins:
  enabled:
    - hermes-vault
  entries:
    hermes-vault:
      settings:
        vault_path: /path/to/notes
        timezone: UTC
```

Use an existing Markdown vault or create an empty directory with the folders `projects`, `topics`,
`sources`, `entities`, `inbox`, and `assets`. For a new vault, create a `log.md` containing
`# Vault Log`. Keep the vault outside Hermes's reserved `<HERMES_HOME>/vault` directory.
Set `timezone` to an IANA time zone for log dates. The default is UTC. Restart a running gateway
after changing its plugin configuration.

Open the skill as `hermes-vault:vault`. For a profile that should use the vault regularly, add a
line to its instructions asking Hermes to load `hermes-vault:vault` before saving, updating, or
recalling long-term notes. The skill uses `vault_info` for the configured path and date and ships
its own references and log script. If toolsets have been customized, enable the `hermes-vault`
toolset alongside the file, terminal and skill tools.

## Git history

The plugin uses an existing Git repository at the vault path or initializes one there. Existing
untracked files become part of the first commit. Git ignore rules apply. The standard index
builder ships with the plugin. To use a compatible custom script, set `index_script` in the
plugin settings to its path, absolute or relative to the active Hermes home.

The commit message contains the user request text, session ID and platform. Cron commits use the
job name as the subject. Interrupted turns use a fallback message if the main hook did not run.
The plugin stores everything locally. Only text parts of a multimodal request go into Git.

Multiple turns can write to the vault at the same time. The commit process is serialized, and a
commit can include edits from several overlapping turns. Run `git revert COMMIT_SHA` in the vault
to undo the combined changes in that commit. Errors are visible in `hermes logs`. Edits remain in
the vault for retry after a Git or index failure. A missing index script logs a warning and still
allows Git to commit.

## Tests

From the Hermes Agent source directory, run the suite with its Python interpreter. The suite
uses temporary Hermes homes and a synthetic vault by default. It exercises the real turn loop,
cron turn worker and plugin dispatcher with simulated model and tool responses.

```sh
PYTHONPATH="$PWD" .venv/bin/python /path/to/hermes-vault/tests/acceptance.py
```

To test with existing content, set `HERMES_VAULT_TEST_FIXTURE` to an exported vault snapshot. The suite
copies it before editing any files.
