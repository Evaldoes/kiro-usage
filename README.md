<div align="center">

# kiro-usage

**Know exactly where your Kiro credits go, right from your terminal and your desktop panel.**

Plan balance · month-end projection · cost per task · live watch · desktop alerts · KDE Plasma widget

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab?logo=python&logoColor=white)](https://www.python.org/)
[![No dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)](pyproject.toml)
[![KDE Plasma 6](https://img.shields.io/badge/KDE%20Plasma-6-1d99f3?logo=kde&logoColor=white)](plasmoid/)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow)](LICENSE)

**English** · [Português](README.pt-BR.md)

<img src="docs/img/en-widget.png" alt="kiro-usage KDE Plasma widget showing plan usage, projection and recent sessions" width="520">

</div>

---

## Why?

Kiro bills in **credits**, and the CLI only tells you how many you have left if you ask. That leaves a few
questions open:

- *Will I run out before the plan resets?*
- *How much did that feature actually cost?*
- *Is that background agent stuck in a loop, burning credits right now?*

`kiro-usage` reads the session files `kiro-cli` already writes on your machine and answers all three.
It needs no API keys and has no dependencies. Your data never leaves your computer.

## Try it in 10 seconds

No Kiro installed? The `--demo` flag uses made-up data, so you can see everything first:

```bash
pipx install git+https://github.com/Evaldoes/kiro-usage
kiro-usage --demo
```

## Features

### 📊 Where did my credits go?

Every session with its credits, context window usage, tool calls and repo. `●` marks a running session,
and `⚠` means the context is almost full, so the agent is about to compact and lose detail.

![Session summary](docs/img/en-summary.png)

### 💳 Plan balance and month-end projection

The real balance comes from the server, including usage from other machines and the IDE. `kiro-usage`
then projects where you will land at reset, based on your pace so far.

![Plan balance](docs/img/en-plan.png)

### 🧾 Cost per task (Jira key or OpenSpec change)

Sessions are grouped by the Jira key in your prompt (`SHOP-142`) or by the
[OpenSpec](https://github.com/Fission-AI/OpenSpec) change the agent worked on. This shows what each
feature cost to build.

![Cost per task](docs/img/en-by-task.png)

### 📝 A task report you can paste into your PR

```bash
kiro-usage --task SHOP-142
```

The report is Markdown: credits, run time, repos, tools and the files the agent wrote. It is ready for
a PR description or a Jira comment.

![Task report](docs/img/en-task.png)

### 📈 Daily history

Each balance check is saved to a local SQLite file, which gives you a day-by-day view of your spending.

![Daily history](docs/img/en-history.png)

### 🔔 Desktop alerts, each sent once

Run `--plan --notify`, or let the widget do it. You get notified when:

- the plan reaches **50% / 80% / 100%**
- the **projection goes over** your plan
- a single session goes past **50 credits** (a likely runaway agent)
- an active session's **context passes 80%**

Each alert fires once per billing cycle, so you won't get spammed.

### 🖥️ KDE Plasma 6 panel widget

The panel shows a mini usage bar, which turns yellow at 70% and red at 90%. Click it to open the popup
shown at the top of this page.

<img src="docs/img/en-panel.png" alt="Panel indicator" width="368">

### ⏱️ Live watch

```bash
kiro-usage --watch
```

This refreshes every 2 seconds and shows the credits spent since you started watching. Run it next to
a long `kiro-cli` job.

## Install

```bash
# CLI
pipx install git+https://github.com/Evaldoes/kiro-usage

# KDE Plasma 6 widget (optional)
git clone https://github.com/Evaldoes/kiro-usage && cd kiro-usage
kpackagetool6 -t Plasma/Applet -i plasmoid        # update later with: -u plasmoid
```

To add the widget, right-click the panel, choose **Add Widgets…** and pick **Kiro Usage**.
The widget runs `~/.local/bin/kiro-usage`, which is where pipx installs it.

## Usage

| Command | What it shows |
|---|---|
| `kiro-usage` | Summary and recent sessions |
| `kiro-usage --plan` | Plan balance and month-end projection |
| `kiro-usage --plan --notify` | Same, plus desktop alerts |
| `kiro-usage --by-task` | Credits per Jira key / OpenSpec change |
| `kiro-usage --task KEY` | Markdown report for one task |
| `kiro-usage --by-repo` | Credits per repository |
| `kiro-usage --daily` | Credits per day (local sessions) |
| `kiro-usage --history` | Daily plan spend (recorded balance) |
| `kiro-usage --watch` | Live view |
| `kiro-usage --json` | Machine-readable output, for your own scripts and bars |
| `kiro-usage --demo …` | Any of the above with fake data |

Filters: `--days N`, `--workspace <part-of-path>`, `--limit N`.
Thresholds: `--thresholds 50,80,100`, `--session-limit 50`, `--context-limit 80`.

The interface is in English by default and in Portuguese when your locale is `pt_*`. To force a
language, set `KIRO_USAGE_LANG=en|pt`.

## How it works

| Data | Source |
|---|---|
| Credits per session | `session_metadata / creditSplit` in `~/.kiro/sessions/*/sess_*/messages.jsonl` (cumulative, so the last value is the total) |
| Context usage | `session_metadata / contextUsage` |
| Plan balance | `kiro-cli chat --no-interactive "/usage"` (a local slash command, no prompt is sent) |
| History and alert state | `~/.local/state/kiro-usage/` |

`kiro-cli` creates an empty session for every `/usage` call. `kiro-usage` makes these calls from its
own folder and deletes only those empty sessions afterwards.

## FAQ

**Does it work with the Kiro IDE?**
The plan balance does, because it comes from the server and includes IDE usage. Per-session details
are only available for `kiro-cli` sessions.

**Tokens?**
Kiro bills in credits, and the token counters in its session files are always zero. Credits are the
number that matters.

**macOS / GNOME?**
The CLI runs anywhere Python and `kiro-cli` run. The widget is KDE Plasma 6 only. For other desktops,
`--json` makes it easy to build an indicator for GNOME (Argos), waybar or polybar. PRs welcome!

## Contributing

Issues and PRs are welcome. To get started:

```bash
python3 -m venv .venv && .venv/bin/pip install -e . pytest
.venv/bin/pytest
python3 scripts/screenshots.py   # regenerate the README images from --demo
```

If `kiro-cli` changes its session format and something reads zero, please
[open an issue](https://github.com/Evaldoes/kiro-usage/issues).

## Disclaimer

This is an independent, community project. It is not affiliated with, endorsed by or sponsored by
Amazon Web Services or Kiro. "Kiro" is a trademark of its respective owner.

---

<div align="center">

If `kiro-usage` saved you from a surprise bill, ⭐ **star the repo** so other people can find it.

MIT © Evaldo Cardoso

</div>
