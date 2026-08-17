# checkpoint-vivo

*[Português](README.pt-BR.md)*

A Claude Code plugin that keeps **where the work stopped** on disk and restores
it into context on its own — at session start, on resume, and after compaction.

The problem it solves isn't losing code: code is in git. It's losing **intent** —
what was being done, why, and above all what was already decided *and discarded*.
Without that, the next session proposes again what you already rejected, and you
burn context re-reading the transcript looking for the answer.

## What it does

Three hooks and one skill:

| Hook | When | What it does |
|---|---|---|
| `SessionStart` | start, resume, after compaction | Injects the checkpoint into context. Warns if the file grew past its ceiling, or if the project's memory got orphaned. |
| `PreCompact` | before compaction (auto or `/compact`) | Writes a mechanical snapshot on its own: `git log`, uncommitted files, the user's most recent requests, and the last thing the agent said it did. |
| `Stop` | end of every turn | If there's a commit newer than the checkpoint, hands the conversation back to the agent asking it to update. |

The `checkpoint` skill teaches the agent to write the part that takes judgment.
The hook handles the mechanical part. The two halves never mix: the automatic
snapshot lives between HTML markers and **never overwrites human-written text**.

## Why the trigger is a commit, not context size

Because the agent cannot read how much of the window it has consumed — no tool
returns that number. Any skill saying "when the window passes 50%, do X" is
asking for a guess dressed up as a measurement.

A commit, on the other hand, is observable. Where the project's rule is to commit
when a block of work closes, "there is a commit newer than the checkpoint" means
exactly "there is a closed block not yet recorded".

## Installation

Through the BalliTech marketplace — add it once:

```bash
claude plugin marketplace add Balli-tech/ballitech-claude-plugins
```

```bash
claude plugin install checkpoint-vivo@ballitech
```

Or clone it directly, no marketplace. Globally, for every project:

```bash
git clone https://github.com/Balli-tech/checkpoint-vivo ~/.claude/skills/checkpoint-vivo
```

Or for a single project, from its root:

```bash
git clone https://github.com/Balli-tech/checkpoint-vivo .claude/skills/checkpoint-vivo
```

**Restart the session afterwards** — hooks are read at startup, so nothing
happens until you reopen.

Requirements: Python 3.10+ available as `py`, `python3` or `python`. No external
dependencies.

## Configuration

Optional, prompted when you enable the plugin. Option names are in Portuguese
because that's how they're declared in the manifest:

| Option | Default | Purpose |
|---|---|---|
| `teto_kb` | `12` | Above this size, the plugin warns that the checkpoint turned into a journal. `0` disables the warning. |
| `arquivo` | `project_checkpoint_da_sessao.md` | File name inside the project's memory folder. |

The `CHECKPOINT_DA_SESSAO` environment variable overrides the full path.

### The 12 KB ceiling is not a guess

This plugin came out of a project where the checkpoint reached **97.5 KB and
1,348 lines** — 25× the second-largest memory file — because every session
*appended* instead of rewriting. Since it's read in full every time a session
starts, the file began costing more context than it saved, and the app started
freezing and restarting.

> **A checkpoint is state, not a journal.** What already shipped is in git.

## One detail worth knowing

The plugin finds the project's memory folder on its own, deriving the slug from
the path the same way Claude Code does: every character outside `[a-zA-Z0-9]`
becomes a hyphen.

That has a consequence which bites occasionally: **renaming the project folder
changes the slug and orphans the memory.** The old directory stays on disk, full,
and the new one is created empty — with no error at all. It happened for real: a
folder named `Relatório` became `Relatórios`, the slug went from `Relat-rio` to
`Relat-rios`, and five memories vanished from context for weeks.

That's why `SessionStart` warns when it finds no checkpoint but there *is* a
memory folder with a very similar slug.

## Three Windows traps already handled here

If you're going to write hooks of your own, these three cost real time:

1. **stdin is not UTF-8.** Claude Code sends the event as UTF-8, but
   `sys.stdin.read()` uses the locale — cp1252 on Windows. Every accented path
   arrives mangled (`á` becomes `Ã¡`), `cwd` points nowhere, and nothing works,
   with no error on screen. Read from `sys.stdin.buffer` and decode explicitly.
2. **stdout isn't either.** A `print` of `→` or `—` raises `UnicodeEncodeError`
   and kills the hook. Reconfigure it to UTF-8.
3. **PowerShell prefixes a BOM** when piping text into a native executable, and
   `json.loads` dies on it. An `lstrip("﻿")` fixes it.

## License

MIT.
