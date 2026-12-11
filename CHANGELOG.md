# Changelog

What changed in each version of Codex App. `/update` shows the new entries before it updates.

## 1.23.0 (2026-12-11)

- **Single mode checks that Codex tested its change.** After a task that changed files, Codex is asked
  once to run the tests if it ran none, or to fix them if the last run failed. Same conversation, so the
  extra turn reads mostly from the cache; a `test` step in `--json`. `CODEX_APP_SINGLE_TESTS=no` turns it off.

## 1.22.1 (2026-12-11)

- **The Codex engine is pinned to 0.172.0**, the version used for real tasks and the benchmark, instead
  of any version from 0.171 up to 0.200. `py main.py --update` installs exactly that version, so a new
  engine never arrives untested. The weekly engine check now opens a pull request that moves the pin.

## 1.22.0 (2026-12-11)

- **Dual and team: a worker that ran no tests is asked to run them** before the review, when passing
  tests would let the review be skipped (a small change, not a web page). It's cheaper than a review on
  the planner's model. In the 1.21.0 benchmark the review was never skipped on median-bug because the
  worker never ran the tests. The worker's instructions now say to run them and report what they showed.
- Fix: the reviewer could be told "Codex recorded no file changes by the worker" when the worker's commands
  had changed files. The changes now come from git, before and after each worker turn.
- Review reasons and test reports show the command the model wrote, not Codex's `pwsh` / `bash` wrapper.
- `--json` adds `before_review_error`, why the project before the review couldn't be recorded. The
  benchmark keeps that tree and says why a run was "not checked".
- Tests no longer read or write your own `~/.codex-app`: every test gets a folder of its own for the
  app's data (`CODEX_APP_HOME`), including the copies of it that `main.py` and `sessions.py` take when they
  load. Before, a test run could add to your usage log, sessions and settings.

## 1.21.0 (2026-11-26)

- **The review has a fresh, small conversation of its own** in dual and team mode: the task, the plan,
  the worker's report, the diff and the test results, on the planner's model (`CODEX_APP_REVIEW_MODEL`
  picks another). In the 1.20.0 benchmark the planner's model made up 67-88% of dual mode's cost, and a
  review in its long conversation re-sent everything it had read while planning, mostly no longer cached.
  `CODEX_APP_FRESH_REVIEW=no` keeps the review in the planner's conversation.
- The app says why each review runs or is skipped, and `--json` has it as `review_reason`. The benchmark
  lists the reason for every run.
- Fix: the record of the project before the review (`before_review_tree`, which the benchmark tests) was
  missing when the worker's commands had written files Codex's Windows sandbox locks. Those files are
  given back first now. The benchmark's "Did the review help?" counts such runs as "not checked".

## 1.20.0 (2026-11-26)

- **Dual and team mode cost less: the planner reviews only when it's worth it.** With
  `CODEX_APP_PLANNER_REVIEW=auto` (the default) the review is skipped when the worker's own tests passed
  and the change is small (200 changed lines or fewer, `CODEX_APP_REVIEW_MAX_LINES`). It still runs when
  tests failed or weren't run, for bigger changes and web pages, and in team mode whenever several
  workers' parts were merged. `always` reviews every change, `never` turns it off.
- **The planner gets the worker's test results** (commands, exit codes, the end of the output) and no
  longer runs the same tests again.
- **The review runs one effort level below the plan** (`high` -> `medium`; `CODEX_APP_REVIEW_EFFORT`).
- `--json` says how the review went (`review`) and gives the project before it (`before_review_tree`).
  The benchmark report adds "Did the review help?": the hidden tests also run on the project before the
  review, so it counts the runs the review rescued or broke.

## 1.19.0 (2026-11-26)

- **Tokens per agent and per step.** `--json` now has `steps` (every turn of the task: plan, work,
  review, fix, browser check, ..., with its tokens, cached input, output, reasoning, tool calls, time and
  cost) and `agents` (the totals of each agent). The benchmark report adds "Where the tokens went": per
  mode and step, the average tokens, share, uncached input and tool calls per run, so it shows what dual
  and team mode spend their extra tokens on.
- The browser check's tokens now count in a task's totals, its cost and `/stats`. They were left out
  before, because the check runs in a thread of its own.

## 1.18.1 (2026-11-26)

- Benchmark: results are saved after every run, so a stopped benchmark keeps the runs it finished. Its report
  says "Partial: N of M planned runs". Before, a long run stopped part-way lost its whole report.

## 1.18.0 (2026-11-26)

- **Files Codex's Windows sandbox locks are given back.** A file that one of Codex's commands writes or
  replaces (not its edit tool) can belong to the sandbox account alone. Then you can't open it, git can't
  read it, and `/undo`, the changed-files list and team merges stop working. After every turn, and in team
  worktrees before merging, the app finds such files and has Codex's sandbox give your account access back.
  It says what it fixed, or how to fix what it couldn't. `CODEX_APP_FIX_PERMISSIONS=no` turns it off.
- **The secret guard no longer stops searches for secret names.** Commands that search for a secret
  file's name, or filter it out (`rg '\.env\b'`, `-notmatch '^\.env'`), stopped Codex before. Careful models
  write these because they are told to avoid secret files. Opening a secret file is still stopped, and now
  also when it is done through a wildcard (`cat .env*`) or a find-then-read pipeline.
- Benchmark: a new complex task, `ledger`, and two task prompts that now state everything their hidden
  tests check (`duration`, `paginate`).

## 1.17.0 (2026-11-26)

- **Plugins** (`/plugins`): Codex's plugin marketplace from Codex App, like the official apps' plugin
  directory. It lists what is installed (and what is off in Codex App), searches what can be installed,
  shows what a plugin adds, and installs or removes one after a yes. A plugin with only skills installs
  directly. One with MCP servers, app integrations, hooks or scheduled tasks reaches outside the project,
  so it is only installed with `--outside-tools`, and it is recorded so a normal start switches it off
  again. Plugins live in Codex's own settings, shared with the official apps.

## 1.16.0 (2026-11-25)

- **Subagents are shown**: when Codex starts helper agents of its own, you see each one start, Codex
  waiting for them, and each one finish or fail, like official Codex's subagent view. Until now they
  worked unseen. Subagents run in conversations of their own, so the secret guard can't stop their
  commands as they start. Instead, after each turn the app looks through what every subagent did and
  warns you if one touched a secret file. The `--json` result counts them. The engine reports tokens
  only for the main conversation, so usage can look lower with subagents.
- **Conversation search**: `/history search <words>` (or `/history <words>`) finds this project's Codex
  conversations by title, first message, git branch or ID, like official Codex's thread search.
  `/history <number>` then carries on with one of the matches. Listings show each conversation's branch.

## 1.15.0 (2026-11-25)

- **Benchmark** (`py bench/run.py`): it measures how often single, dual and team mode get fixed tasks right,
  and what that costs. Six tasks each start as a fresh project that Codex App works on as usual. Only
  then are the task's hidden tests added, and a run passes only if they all pass. The report gives each
  mode's pass rate, median time, median tokens and cost. `--check` makes sure every task is fair, with no
  model (the normal tests run it), and the `benchmark` GitHub workflow runs it by hand with an
  `OPENAI_API_KEY` secret.

## 1.14.0 (2026-11-25)

- **Browser check** in dual and team mode, like the official Codex app's in-app browser verification. When
  the worker changes web files, a separate read-only checker opens the changed pages in a headless
  browser before the planner's verdict. It runs only on this computer, with no clicks that need a yes,
  and reports whether they load and show the change. The planner weighs that like a test result. The app
  serves the project folder on 127.0.0.1 for the check, never secret files or `.git`, or uses your dev
  server's address (`/browser check http://localhost:3000`). `/browser check off` or
  `CODEX_APP_BROWSER_CHECK=no` turns it off. It needs Playwright.

## 1.13.0 (2026-11-25)

- **`/pr fix`**: Codex fixes a pull request's failing checks and open review comments, like the official
  Codex app's pull request review. The app reads them with `gh`: the failing checks with the end of each
  failed GitHub Actions log, unresolved review threads, and reviews that ask for changes. It shows what
  it found and asks, Codex makes the fixes and runs the checks, and then `/commit` and a push update the
  pull request, each after a yes. Logs and comments are given to Codex as data to judge, never as orders.

## 1.12.0 (2026-11-25)

- **Memory between conversations** (`/memory`), like official Codex's memories. Codex App now keeps short
  notes about each project (how to build and test it, its conventions, your decisions) and your
  preferences for all projects. Each new conversation starts with them. Codex adds a note by ending its
  answer with `REMEMBER: <fact>` (no extra model call), for example when you say "remember that ...".
  Every new note is shown, anything that looks like a secret is refused, and notes are given to Codex as
  data, not instructions. They are kept in `~/.codex-app/memory.json`, outside the project. `/memory`
  lists, adds, forgets or clears them, and `/memory off` or `CODEX_APP_MEMORY=no` turns memory off.

## 1.11.0 (2026-11-25)

- **Scheduled tasks** (`/schedule`), like official Codex's automations: `/schedule weekdays 09:00 run the
  tests and fix what fails` runs that task by itself at those times, with this session's mode and
  settings. It uses Windows Task Scheduler (only while you are signed in, no window, never twice at
  once) or cron on Linux and macOS. Runs never ask anything, so they never use `full` permission or the
  `ask` approval mode. Each run's result and log are kept. `/schedule log <id>` shows them,
  `/schedule undo <id>` puts the files back as they were before the last run, and
  `/schedule run|remove <id>` runs one now or deletes it.
- `--json` results now include `before_tree`: the git snapshot of the project's files before the task.

## 1.10.0 (2026-11-25)

- **Team mode: each worker in its own git worktree**, the way official Codex keeps parallel work apart.
  Workers no longer see each other's half-written files or test runs. Each worker's copy starts from the
  project as it is now, uncommitted changes and new files included (ignored files such as `.env` are
  not copied). When the workers are done, their changes are merged back into the project folder with
  git's three-way merge, so parts that edit different lines of one file both land. A part that conflicts
  is left out, and the planner is told to have it redone. Your branches, index, stash and commits are
  never touched, and the worktrees are removed afterwards. This needs git 2.40 or newer and a git
  project; otherwise, or with `CODEX_APP_TEAM_WORKTREES=no`, workers share the project folder as before.

## 1.9.1 (2026-11-25)

- **Misuse protection for the browser**, whatever the user says or approves:
  - attack strings (SQL, script, command, template and Log4Shell-style injection, path traversal; also
    URL-encoded) are refused in typed text and addresses, while ordinary text and code still work;
  - private, link-local and cloud-metadata addresses are blocked for every request a page makes,
    redirects included (localhost stays allowed; `CODEX_APP_BROWSER_PRIVATE=yes` allows them);
  - rate limits stop brute force and floods; pages with a CAPTCHA are never clicked or typed into;
  - `CODEX_APP_BROWSER_SITES` limits the browser to listed sites;
  - every action and refusal goes into a misuse log (never what was typed); `/browser log` shows it;
  - Codex is told never to attack, scan or test the security of any site.
- Fixed: a public page could redirect the browser to a private address, because Playwright doesn't route
  the target of a redirect. The browser now checks where every redirect points before following it.

## 1.9.0 (2026-11-25)

- **Built-in browser** (`--browser`, `/browser on`): Codex can visit websites and act on them when you
  ask. It is Codex App's own private browser (your installed Edge or Chrome with a fresh, empty profile,
  so none of your sign-ins), in a window you can watch. Clicks and submits that buy, send, post, delete or
  the like wait for your y/N; it never types passwords or card numbers; web pages reach Codex as
  untrusted data; only http and https open and downloads are blocked. The rules are in the browser's own
  code. Needs `py -m pip install playwright`.

## 1.8.1 (2026-11-25)

- **Fixed (safety)**: computer use, browsers and account plugins are now off in Codex App by default.
  Codex App shares the Codex engine's settings with the official Codex apps, so plugins they installed
  (computer use, browser, Chrome, Slack, Google Calendar ...) also reached Codex App's conversations.
  Those tools work outside the sandbox, beyond `workspace` permission, the secret guard and the
  system-folder protection, and the computer-use tool is marked read-only, so approvals don't stop it.
  The app now starts the engine with them switched off for its own conversations (your Codex settings
  aren't changed) and lists what it switched off; `--outside-tools` turns them on. The desktop app's
  computer-use hook no longer runs after Codex App's turns.

## 1.8.0 (2026-11-25)

New engines are tested before you get them, and every update says what's new.

- **Weekly engine check on GitHub**: every Monday the newest Codex engine is installed and all tests
  and the offline self-test run with it on Windows and Linux. If it passes and the app doesn't accept
  it yet, a pull request widens the accepted range; if it fails, an issue says what broke.
- **What's new**: `/update`, `--version` and the daily notice show the CHANGELOG entries of every
  version between yours and the new one, instead of commit titles.
- **GitHub Releases**: raising the version publishes a release with its CHANGELOG notes.
- **Faster tests** (about 2 minutes instead of 3 on Windows) and a coverage report on GitHub.

## 1.7.0 (2026-11-24)

Checked on every change, scriptable, and real costs.

- **Tests on GitHub**: every pull request and push to `main` runs all tests on Windows and Linux, plus
  the offline part of `--selftest` (`--selftest --offline`). No key is needed and nothing is billed.
- **`--json`**: one task, and only its result on stdout as JSON (answer, files changed, tokens, cost,
  success), for scripts, scheduled jobs and CI. The exit code says whether it succeeded.
- **`/export [file]`**: the conversation as Markdown, with commands, their output and diffs.
- **`/prices`**: enter your models' prices once; `/usage` and the line after each task show dollars.
- **`/stats [days|all]`**: tokens and cost per day and per project, from a usage log that never holds
  your messages.

## 1.6.0 (2026-11-24)

Safe engine updates, Codex's own review, and help for long sessions.

- **`--selftest`**: checks in a few seconds, without a model turn, that the Codex engine still has
  everything Codex App uses. `--update` now runs it after installing a new engine and puts the old one
  back if anything fails (before, it only checked that the engine started).
- **`/review`** uses Codex's own code review (`review/start`), as official Codex does, and falls back
  to the app's review instructions if it isn't available. Review and commit-message conversations are
  kept out of Codex's history.
- **`/history`**: Codex's conversations for this project from every Codex client, including the official
  Codex CLI, with who made each; `/history <number>` carries on with one.
- **Auto-compact** when only 10% of the context is left, and **`/queue <task>`** to line up the next task
  while Codex works.
- Fixed: Ctrl+C now really stops Codex; before, the app stopped waiting while Codex carried on in the
  background, and its work could mix with the next message.
- Fixed: the secret guard no longer stops commands that leave secret files out (such as
  `Where-Object { $_ -ne '.env' }`), and a turn that can't be wound back after a guard stop now gets
  a fresh conversation, so what Codex read is never sent again.

## 1.5.0 (2026-11-24)

More reliable, and the work goes straight to git.

- **Automatic retries**: a turn that fails because OpenAI is busy or had an internal error is tried
  again after 5, 15 and 45 seconds, carrying on where it stopped (`CODEX_APP_RETRIES`).
- **Limit warnings**: with a ChatGPT sign-in, `/status` shows plan limits and their reset times, the app
  warns once a limit is 80% used, and says when one is hit.
- **`/commit`**: Codex writes the commit message from the diff; you approve or edit it. Secret files
  are never committed.
- **`/pr`**: pushes the work to a branch and opens a pull request with GitHub's `gh`, after asking;
  commits made on `main` move to a new branch first.
- **`/save`**: remembers this project's mode, power, profile, permission and models for the next start.
- **Finish signal**: a beep and a Windows notification when a task took 30 seconds or more.

## 1.4.0 (2026-11-24)

Safer and more capable: undo, a secret guard, and Codex's tools and skills.

- **`/undo`**, as in official Codex: puts the files and the conversation back to before your last
  message (again to go further back), after showing what it will change. In a git project it uses
  private snapshots that never touch your index, branches or history, and never changes files your
  `.gitignore` leaves out.
- **Secret guard**: when Codex starts to read or change a secret file (`.env`, keys, credentials,
  databases, `data/`, `.ssh/` ...), the turn is stopped and taken out of the conversation, so what Codex
  read is never sent to OpenAI again. Requests to leave the sandbox that touch secret files are refused.
  The app lists the secret files in a project at start; `/secrets` lists them and turns the guard on or off.
- **`/mcp`** lists Codex's MCP servers (external tools) with their status and tools, and **`/skills`**
  lists its skills; `$name` in a message attaches a skill.
- Fixed: on Windows, `/diff` and the background update check could hang since 1.3.0, because git
  inherited the input the steering thread was reading. Every command the app starts now gets its own.

## 1.3.0 (2026-11-24)

The most powerful Codex App yet. Every new feature was tested with real tasks on Codex engine 0.172.0.

- **Goal mode** (`/goal`, `--goal`, as in official Codex): Codex keeps working on its own, over as many
  turns as it needs, until the goal is done. `--budget 500k` stops it after about that many tokens.
- **Team mode** (`--mode team`): the planner splits a task into parts that touch different files, and
  up to 3 workers (`--team-size`) do them at the same time; the planner then checks everything.
- **Steering**: type while Codex works to add instructions to what it's doing; `/stop` stops it.
- **Power presets** (`/power`, `--power`): `high` and `max` switch every role to the most capable model
  at higher effort; `normal` goes back.
- **Task profiles** (`/profile`, `--profile`, default `auto`): chat is answered directly at low effort
  (and in dual/team mode without the worker), maths gets at least high effort and checks its answer,
  coding works as before.
- **Structured verdicts**: in dual and team mode the planner's verdict comes as structured output, so it
  can't be missed or misread. It falls back to text if an engine or model can't do that.

## 1.2.2 (2026-11-24)

`--approval ask` tested with real tasks on Codex engine 0.172.0, and fixed.

- Codex now asks to change files outside the project folder instead of refusing outright. The 1.2.0
  rule "never touch anything outside the project folder" stopped it from asking at all. System folders,
  the registry, disks and the like are still never allowed.
- The approval prompt shows the command itself (`curl -sI https://example.com`), not the PowerShell
  wrapper Codex puts around every command on Windows. The system-folder check also looks at the
  command itself, so the wrapper's path under `C:\Program Files` can never cause a wrong refusal.
- A refused command shows "did not run" instead of "exit code None".

## 1.2.1 (2026-11-24)

Faster to start, and cheaper in dual mode.

- The daily update check runs in the background while Codex starts, with GitHub and PyPI asked at the
  same time. Starting no longer waits for it (before, a start with the check due took about 10 s; now
  about 4 s, the same as any start), and quitting never waits for it either. Its notice shows at the
  first prompt after it's ready. If you quit before it finishes, the next start checks again.
- `--version` and `/version` ask GitHub and PyPI at the same time (about 2 s instead of 4 s).
- Dual mode: the planner gets the worker's exact diff with its report, so it reviews the changes
  instead of re-reading whole files, which saves tokens on every review round.

## 1.2.0 (2026-11-24)

Closer to official Codex, and safer for the system disk.

- New commands, as in official Codex: `/model`, `/status`, `/diff`, `/review` (uncommitted changes, a
  branch, a commit, or your own instructions; read-only), `/compact`, `/new`, `/fork`, `/rename`,
  `/logout`, `/mention`, `/image`, `/approval`. `/permissions`, `/approvals` and `/quit` work as aliases.
- `@path` in a message attaches that file; `--image` and `/image` attach pictures.
- While Codex works: its plan as a checklist, the diff of the files it changed, and after each answer
  the tokens used and how much context is left.
- Options as in official Codex: `--cd`/`-C`, `-m`, `--effort`, `--sandbox`/`-s` (with official names
  `read-only`, `workspace-write`, `danger-full-access`), `--ask-for-approval`/`-a`, `--image`/`-i`,
  `--search`, and `-c key=value`. **`-c` now means `--config`**; use `--continue` to carry on.
- `--approval ask` (experimental): you answer y/n when Codex wants to leave the sandbox.
- System protection: the app refuses a disk root, a system folder or your whole home folder as the
  project; refuses requests that would format disks, change the registry or boot settings, delete
  system folders and the like; and `full` permission needs you to type `yes`.
- Efforts `none` and `minimal` are accepted, as Codex offers them.

## 1.1.1 (2026-11-24)

- `py main.py --update` exits with an error when a check couldn't be done or an update didn't work
  (for example GitHub or PyPI out of reach). Being already up to date is not an error.
- The daily update check tries again at the next start when it couldn't reach GitHub or PyPI,
  instead of waiting a day.
- With no Codex engine installed and no version this app accepts, `--version` says so instead of
  "up to date".
- The start message only says "Codex reads" for `AGENTS.md`. Codex doesn't read `CLAUDE.md`.

## 1.1.0 (2026-11-21)

- The Codex engine updates too: `py main.py --update` installs the newest `openai-codex` that this
  app version accepts (the range in requirements.txt), checks it starts, and puts the old one back
  if it doesn't.
- The daily check, `/version` and `--version` cover both the app and the engine. `/update` inside
  the app says when a new engine is waiting.
- requirements.txt: `openai-codex>=0.171,<0.200` and `packaging`.

## 1.0.1 (2026-11-21)

- `webhost-install.txt`: installing Codex App on a Windows PC and on Mountain Web Hosting.

## 1.0.0 (2026-11-21)

- Built on OpenAI's Codex Python SDK (`openai-codex`, from github.com/openai/codex).
- A) Single model mode (gpt-6.2-sol) and B) dual mode (gpt-6.2-astra planner in a read-only
  sandbox, gpt-6.2-sol worker, with review rounds; the planner runs the tests itself).
- Permissions through Codex's sandbox: plan, workspace, full. Requests to leave it: deny_all or auto_review.
- Sign-in with OPENAI_API_KEY or a ChatGPT account (`/login`).
- Saved conversations (`--continue`, `/sessions`, `/resume`), `/init` for AGENTS.md, `/models`, `/usage`.
- Updates from GitHub: `/update` or `py main.py --update`, with a daily check.
