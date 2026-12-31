# 🧮 FormulaOS

> **FormulaOS — a brain for AI (AI Core).**
> An operating system for generative-AI minds, built entirely from atomic, flat, formula-based skills.

## What is this?

FormulaOS is a plugin marketplace for AI coding agents: **39 plugins / 508 skills** for Claude Code, most of which also run on Codex CLI and Antigravity. Together they give an agent a persistent working structure: tasks, notes, memory, sessions and projects stored as plain files, plus the rules and tools to work with them.

Each skill is kept as short as possible, written as compact formulas instead of long prose. The long-term goal is an AI brain for a humanoid robot, built with as few skills as possible.

**Before you install**

- The skills are written mainly in **Traditional Chinese** and mathematical notation. An English version is not available yet.
- Some packages include **hooks**: scripts that run automatically on your machine, for example to block a secret from being written to a file. Read a package's `hooks/` folder first if you want to know what it runs.
- Hooks and many skills need Python 3.10 or later and PyYAML. The hooks are tested on Linux (including WSL2) and do not run on native Windows.
- The project is pre-1.0. Names and behavior can still change between versions.

## Install

```
/plugin marketplace add Yippine/Formula-OS
/plugin install core-foundation@formula-os
/plugin install core-session@formula-os
/plugin install core-task@formula-os
```

`core-foundation` and `core-session` are the shared base: other packages call scripts in both, so install these two first. Then add only the packages you need, for example `core-task` for task tracking or `core-note` for notes.

Choose the install scope that fits you (all three are supported):

```
claude plugin install {slug}@formula-os --scope user      # every project on this machine (global)
claude plugin install {slug}@formula-os --scope project   # this repo, shared with the team via .claude/settings.json
claude plugin install {slug}@formula-os --scope local     # this repo, only you (.claude/settings.local.json)
```

## Turn it on in a project

Installing makes the skills available everywhere. The hooks that load the shared rules and guard file writes stay off until a project has a `.ai-core` folder. In the project root, pick one:

```
mkdir .ai-core               # keep this project's tasks, notes and memory in the project itself
ln -s ~/.ai-core .ai-core    # or share one set of data across projects (add .ai-core to .gitignore)
```

`~/.ai-core` is created for you the first time you open Claude Code after installing `core-foundation` and `core-session`. Open a new session after either command. Once a project is on, every subagent call needs a one-line `ModelFit: {model}｜{reason}` in its prompt; the agent is told how to add it.

To turn the hooks off again, remove the `.ai-core` link (or rename the folder: it holds your data), or set `AI_CORE_HOOKS=0` for one session. The hooks and scripts also need the Python package PyYAML (`python3 -m pip install --user pyyaml`).

## Packages

| Family | Packages | What you get |
|---|---|---|
| `core-{entity}` | 16 | Create, read, update, archive, link and sort one kind of record (task, note, memory, session, …) |
| `core-foundation` | 1 | Required base, together with `core-session`: shared rules and mechanisms (71 skills) |
| `core-role-*` | 3 | Reasoning roles for thinking, system design and general work |
| `tool-*` | 7 | General tools by object: media, note, office, persona, git, dev, accounts |
| `connect-*` | 6 | External services (Google Workspace, GitHub, YouTube and Bilibili, codebase memory, web note sources, agent CLIs) |
| `frappe-*` | 3 | Frappe stack by object: app / feature / site |
| `web`, `os-windows`, `hermes` | 3 | Web dev, Windows OS, Hermes agent |

## Other hosts: Codex CLI and Antigravity (agy)

The same packages install as-is; nothing extra to generate.

```
# Codex CLI: reads .claude-plugin/marketplace.json and each package's plugin.json / hooks/hooks.json directly
codex plugin marketplace add Yippine/Formula-OS
codex plugin add {slug}@formula-os

# Antigravity (agy): converts a Claude-format package on install (clone this repo first)
agy plugin install {path-to-Formula-OS}/plugins/{slug}
```

### What works on each host

Tested with Claude Code 2.1.351 (2026-12-17), Codex CLI 0.179 and agy 1.6.1 (2026-12-22).

| | Claude Code | Codex CLI | agy |
|---|---|---|---|
| Install the same packages | ✅ | ✅ | ✅ |
| Use skills and the scripts they call | ✅ | ✅ see the skill list setting below | ✅ |
| Shared rules and your preferences loaded at session start | ✅ | ✅ | ✅ including subagents |
| Write guards (for example, blocking a secret from being written) | ✅ | ✅ | ✅ file writes and terminal commands, including those made by subagents |
| Reminders when you send a message | ✅ | ✅ | ❌ not yet: `agy plugin install` drops this event when it converts a package |
| Gates for starting another AI tool from the terminal and for endless polling loops | ✅ | ✅ | ✅ |
| Two-window workflow (discuss / develop windows that ring each other) | ✅ | ❌ single window | ❌ single window |

On agy, a write guard that cannot read the request, crashes or times out blocks the write and says why, because agy would otherwise let it through. If a guard gets in your way after an agy update, start agy with `AI_CORE_HOOKS=0` to turn the guards off for that session.

**Codex: raise the skill list limit if you install every package.** By default Codex keeps its skill list to about 2% of the context window, so with every package installed (about 508 skills) roughly half are left out of the list. Add this to `~/.codex/config.toml` and all of them fit, as names without descriptions (tested with Codex CLI 0.179):

```toml
[skills]
max_context_tokens = 10000
```

The list then takes up to 10,000 tokens of context. If you would rather keep it small, install `core-foundation`, `core-session` and the `core-*` / `tool-*` packages you actually use (about 250 skills or fewer). Skills that fall out of the list are still reachable: the resident layer tells the model where each `{entity}-{action}` skill's `SKILL.md` lives so it can read it directly.

## Your data

The plugins contain no user data. What you create (tasks, notes, memory, sessions) is stored in `.ai-core/` in your project or home folder and stays on your machine unless you commit it or use a skill that sends it to an outside service.

## Contributing

Bug reports and suggestions are welcome in [Issues](https://github.com/Yippine/Formula-OS/issues). The files under `plugins/` are generated from a separate source repository, so a pull request here cannot be merged directly. Please open an issue instead.

## License

[MIT](LICENSE). Bundled third-party files keep their own licenses.
