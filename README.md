# BJIT Holiday MCP

A small command-line chat app that answers questions about BJIT holidays.

You type a question such as *"What holidays are in December?"*. Claude decides which
holiday tool to use, the tool reads BJIT's holiday calendar (a password-protected CSV
feed), and Claude answers in plain language.

> **Note:** the holiday feed only ever contains the **current year**. Asking about
> another year returns no holidays, not an error.

---

## Contents

1. [What you need before you start](#1-what-you-need-before-you-start)
2. [Install uv (one time)](#2-install-uv-one-time)
3. [Open the project folder](#3-open-the-project-folder)
4. [Install the project's packages](#4-install-the-projects-packages)
5. [Create the `.env` settings file](#5-create-the-env-settings-file)
6. [Run it](#6-run-it)
7. [How to use it](#7-how-to-use-it)
8. [Troubleshooting](#8-troubleshooting)
9. [How it works](#9-how-it-works)
10. [Project files](#10-project-files)

---

## 1. What you need before you start
- Get Cluade Bridge project from repository link: https://github.com/rubel014/fir-claude-bridge.git
- Get source code from repository link: https://github.com/rubel014/BJIT_HOLIDAY_MCP.git
- A Windows 10 or Windows 11 PC with an internet connection.
- This project's source code, already copied to a folder on the PC
  (for example `C:\Projects\BJIT_HOLIDAY_MCP`).
- **Holiday feed details**, from whoever manages the BJIT holiday feed:
  - the feed URL, and
  - either a username and password, **or** a Basic auth token.
- **The Claude bridge application, running at a URL** such as `http://127.0.0.1:8791`.
  See [About the Claude bridge](#about-the-claude-bridge) below.

### About the Claude bridge

This app **does not use an Anthropic API key** (`ANTHROPIC_API_KEY` / `CLAUDE_API_KEY`).
Instead, it sends every request to a separate **Claude bridge** application, which talks to
Claude for it. That way you don't need an API key of your own.

- The bridge is **not part of this project**. Get it, and how to start it, from your team.
- It must be **running before you start this app**, and stay running while you use it.
- When it runs on your own PC it is usually at **`http://127.0.0.1:8791`**. You put this
  URL in `CLAUDE_BRIDGE_URL` in the `.env` file ([step 5](#5-create-the-env-settings-file)).
- The app only uses one endpoint of the bridge: `POST <bridge URL>/generate`.

If the bridge is not running, the app still starts, but every question fails with
`Cannot reach Claude bridge at …`.

You do **not** need to install Python yourself: the `uv` tool below downloads the right
Python version automatically.

---

## 2. Install uv (one time)

`uv` is the only tool you install. It downloads Python and the project's packages for you.

All commands in this guide are typed into **PowerShell**.
To open it: press the **Windows** key, type `PowerShell`, and press **Enter**.

```powershell
winget install --id astral-sh.uv -e
```

> If `winget` is not recognised, install **App Installer** from the Microsoft Store and try
> again, or use uv's own installer instead:
>
> ```powershell
> powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
> ```

Then **close PowerShell and open it again** (newly installed programs are only found in a
new window), and check that uv works:

```powershell
uv --version
```

It should print a version number.

---

## 3. Open the project folder

In PowerShell, go to the folder that holds the source code (the one containing
`main.py`). Use your own path:

```powershell
cd "C:\Projects\BJIT_HOLIDAY_MCP"
```

> **Tip:** in File Explorer, open the project folder, click the address bar, type
> `powershell` and press **Enter**. PowerShell opens already inside that folder.

**Every command from here on must be run inside the project folder.**

---

## 4. Install the project's packages

```powershell
uv sync
```

This downloads a suitable Python (3.10 or newer) if you don't have one, creates a private
environment in a `.venv` folder, and installs the exact package versions listed in
`uv.lock`. It can take a minute the first time.

---

## 5. Create the `.env` settings file

The app reads its settings and passwords from a file named `.env` in the project folder.
This file is **not** included in the download (it holds secrets), so you create it.

1. Create the file and open it in Notepad:

   ```powershell
   notepad .env
   ```

   Notepad asks whether to create a new file: click **Yes**.

2. Paste this in, and replace the values in `< >` with your own:

   ```ini
   # --- Claude bridge (required; replaces an Anthropic API key) ---
   # URL where the Claude bridge application is running.
   CLAUDE_BRIDGE_URL=http://127.0.0.1:8791
   # Optional label only; the bridge chooses the model itself.
   CLAUDE_MODEL=

   # --- BJIT holiday feed (required) ---
   HOLIDAY_API_URL=<holiday feed URL>

   # Sign in with EITHER a username and password ...
   HOLIDAY_API_USERNAME=<username>
   HOLIDAY_API_PASSWORD=<password>
   # ... OR a Basic auth token: only the part after "Basic ", without the word Basic.
   # If a token is set, the username and password are ignored.
   HOLIDAY_API_BASIC_TOKEN=

   # --- Optional ---
   # Seconds to wait for the holiday feed before giving up.
   HOLIDAY_API_TIMEOUT_SECONDS=20
   # Use DEBUG for more detail, WARNING for less.
   LOG_LEVEL=INFO
   ```

3. Save (**Ctrl + S**) and close Notepad.

> **Check the file name.** It must be exactly `.env`, not `.env.txt`. Run `dir -Force` in
> PowerShell to see it. If it shows `.env.txt`, fix it with `ren .env.txt .env`.

**Keep `.env` private:** never share, email or upload it, or paste it into chat.

---

## 6. Run it

First start the **Claude bridge** application and leave it running (see
[About the Claude bridge](#about-the-claude-bridge)). Then, in PowerShell in the project
folder:

```powershell
uv run main.py
```

You should see:

```
Holiday MCP chat is ready.
Tools: get_holidays_by_month, get_holidays_csv
Prompts: /holidays_for_month, /annual_holiday_list
Resources: @holidays://csv, @holidays://{year}/{month}
Type /exit to quit.
>
```

Next time, you only need to open PowerShell in the project folder and run
`uv run main.py` again.

---

## 7. How to use it

Type at the `>` prompt and press **Enter**.

### Ask in plain language

```
> What holidays are in December?
> How many holidays are left this year?
> Is there a holiday in May?
```

### Use a ready-made command

| Command | What it does |
|---|---|
| `/holidays_for_month <year> <month>` | Table of the holidays in one month, e.g. `/holidays_for_month 2026 12` |
| `/annual_holiday_list` | Table of every holiday this year |
| `/exit` (or `/quit`, or **Ctrl + C**) | Quit the app |

Months are numbers from `1` (January) to `12` (December).

### Attach holiday data with `@`

Put a resource address, starting with `@`, anywhere in your question. The app reads that
data from the server and sends it to Claude together with your question.

| Mention | What gets attached |
|---|---|
| `@holidays://csv` | The full holiday list for this year (CSV) |
| `@holidays://<year>/<month>` | The holidays in one month (JSON), e.g. `@holidays://2026/12` |

```
> @holidays://csv How many holidays are there this year?
> @holidays://2026/12 Summarize these holidays
```

If the address is wrong (for example `@holidays://2026/xx`), the app prints
`Could not read resource …` and nothing is sent to Claude.

### Quick check of every feature

Run these one after another to try every tool, resource and prompt once:

```
> What holidays are in December 2026?
> Show me the full holiday list
> @holidays://csv How many holidays are there this year?
> @holidays://2026/12 Summarize these holidays
> /holidays_for_month 2026 12
> /annual_holiday_list
> /exit
```

| Line | Tests |
|---|---|
| 1 | Tool `get_holidays_by_month` |
| 2 | Tool `get_holidays_csv` |
| 3 | Resource `holidays://csv` |
| 4 | Resource `holidays://{year}/{month}` |
| 5 | Prompt `holidays_for_month` |
| 6 | Prompt `annual_holiday_list` |

---

## 8. Troubleshooting

| You see | What to do |
|---|---|
| `uv` or `winget` "is not recognized" | Close PowerShell and open a new one. If it still fails, repeat [step 2](#2-install-uv-one-time). |
| `Failed to spawn: main.py` or `No such file` | You are not in the project folder. See [step 3](#3-open-the-project-folder). |
| `CLAUDE_BRIDGE_URL is not set` | `.env` is missing, misnamed (`.env.txt`), not in the project folder, or the line is empty. See [step 5](#5-create-the-env-settings-file). |
| `Cannot reach Claude bridge at …` | Start the Claude bridge application, and check that `CLAUDE_BRIDGE_URL` in `.env` matches the URL it runs at (e.g. `http://127.0.0.1:8791`). |
| `Claude bridge returned HTTP …` | The bridge is running but failed the request. Check the bridge's own window or logs. |
| `Server configuration is missing HOLIDAY_API_…` | Fill in that setting in `.env`. |
| `The holiday service rejected authentication` | The username/password or token is wrong. A token must **not** include the word `Basic`. |
| `The holiday service timed out` / `Could not connect to the holiday service` | Check the URL, your network or VPN, or raise `HOLIDAY_API_TIMEOUT_SECONDS`. |
| A month in another year shows no holidays | Expected: the feed only contains the current year. |
| `Could not read resource holidays://…` | Check the address: `@holidays://csv`, or `@holidays://<year>/<month>` with numbers, e.g. `@holidays://2026/12`. |
| `Usage: /holidays_for_month <year> <month>` | The command needs a year and a month, e.g. `/holidays_for_month 2026 12`. |
| `uv sync` fails with a network error | Check your internet connection or proxy, then run it again. |

---

## 9. How it works

```
 You ──► main.py (chat loop) ──► Claude bridge      decides which tool to call
              │
              └──► MCP client ──► MCP server ──► BJIT holiday feed (CSV over HTTPS)
```

1. `main.py` starts `mcp_server.py` in the background and talks to it through the
   **Model Context Protocol (MCP)**.
2. Your question, plus the list of available tools, is sent to the Claude bridge.
   A `/command` is first expanded into the server's prompt text, and each `@holidays://…`
   mention is first replaced by that resource's data.
3. If Claude asks for a tool, the server downloads the holiday CSV, filters it if needed,
   and returns JSON or CSV.
4. The result goes back to Claude, which writes the final answer.

What the server offers:

| Kind | Name | Returns |
|---|---|---|
| Tool | `get_holidays_by_month(year, month)` | JSON: the holidays that fall in that month (date ranges included) |
| Tool | `get_holidays_csv()` | The full current-year CSV |
| Prompt | `holidays_for_month` | Asks Claude for a month's holidays as a table |
| Prompt | `annual_holiday_list` | Asks Claude for the full-year list as a table |
| Resource | `holidays://csv` | The full current-year CSV, attached with `@holidays://csv` |
| Resource | `holidays://{year}/{month}` | JSON for one month, attached with e.g. `@holidays://2026/12` |

The holiday feed must be a UTF-8 CSV with at least the columns `Holiday`, `Date` and `Day`.
`Date` is `YYYY-MM-DD` or a range such as `2026-05-26 to 2026-05-31`.

---

## 10. Project files

| File | Purpose |
|---|---|
| `main.py` | Starts the app: the chat prompt, the `/` commands and the `@` resource mentions |
| `mcp_server.py` | The MCP server: fetches and parses the holiday feed and defines the tools |
| `mcp_client.py` | Connects to the server and calls its tools, prompts and resources |
| `core/chat.py` | The chat loop: ask Claude, run the tools it requests, repeat |
| `core/claude.py` | Talks to the Claude bridge |
| `core/tools.py` | Finds and runs the tools Claude asks for |
| `pyproject.toml`, `uv.lock` | The package list and the exact versions |
| `.env` | Your settings and secrets (you create it; keep it private) |
