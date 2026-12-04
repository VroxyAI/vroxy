# Changelog

## 0.63.0

### Changed
- `vroxy init`'s per-subfolder prompt gains an `ignore` answer: `y`
  creates the room+agent, `n` skips it, `i` (or `ignore`) skips it and
  adds the folder to the `.vroxy` `ignore` list, so it stays skipped on
  every later run without re-answering. Newly-ignored folders are
  persisted back to the `.vroxy` file on the spot.

## 0.62.0

### Changed
- `vroxy init` now bootstraps the `.vroxy` file itself and asks before
  giving a subfolder a room. Running it in a folder writes a `.vroxy`
  (`workspace = <name>`, default `ignore = node_modules, vendor`) when
  one isn't there, resolves the workspace from `vroxy init <ws>` /
  `-w` / an existing `.vroxy` / a prompt listing your workspaces, and
  then prompts per first-level subfolder — "Room for 'web'? [Y/n]" —
  instead of provisioning everything. `--yes` gives every subfolder a
  room without asking; `--dry-run` prints the plan. Idempotent as
  before.

## 0.61.0

### Added
- `vroxy init` provisions a workspace's dispatch agents from the folder
  tree it's run in. It reads the `.vroxy` file, creates a root agent
  (default `dispatch`, `--name` to override) plus one agent per
  first-level subdirectory — skipping the `.vroxy` `ignore` list and
  hidden folders — and is idempotent (agents that already exist are
  skipped). `--dry-run` prints the plan without writing. Each agent
  gets its own room pinned to it, and is seated across the workspace's
  dispatch rooms so `@web` / `@flutter` route to it from the general
  room. Needs a mobile token (`vroxy login --mobile`).

## 0.60.0

### Added
- `vroxy` now discovers the workspace from a `.vroxy` file at (or above)
  the current directory, so a command run anywhere inside a checkout
  resolves the workspace without an argument: `vroxy agents`,
  `vroxy doctor`, `vroxy read #general`, `vroxy post #general "…"`,
  `vroxy search "…"`, `vroxy usage`, `vroxy targets`, and
  `vroxy dispatch` all work from the tree. The file is line-based
  `key = value` — `workspace = <name or hashid>` and an optional
  `ignore = a, b, c` list of first-level folders provisioning should
  skip (parsed now, consumed by provisioning). The nearest ancestor
  wins, so a subfolder can point at a different workspace than its
  parent.
- Workspace resolution order: the `-w`/`--workspace` flag, then
  `VROXY_WORKSPACE`, then the positional, then `.vroxy` discovery from
  `-C`/`--directory` (default cwd). When the workspace is otherwise
  known, a single positional to `read`/`post`/`search` is the payload
  (`vroxy read #general`), not the workspace; without one, the first
  positional is still the workspace, exactly as before.

## 0.59.0

### Added
- A dispatch agent can now upload a file it produced into the room it is
  answering. A harness ends its reply with `ATTACH: <path>` lines;
  dispatch uploads each (multipart, over the same bearer token the cable
  uses) to the new `POST /api/v1/dispatch_uploads` endpoint and staples
  the resulting Upload to its `room_reply`, so a generated report or
  screenshot lands as a normal attachment chip — never as raw text. A
  failed or missing path is skipped, never raised: a bad attachment must
  not cost the room its answer. Server side (vroxy_web): the endpoint
  owns the Upload under the agent's bot user, and `room_reply` now
  accepts `upload_hashids`.

## 0.58.1

### Added
- `install.sh --dispatch` now offers to pin the default harness when the
  box has more than one coding CLI. After the env file is written and
  before the unit starts it lists the engine-bearing harnesses actually
  installed and seeds the chosen one into the same
  `~/.cache/vroxy-dispatch/engine-<id>` state `/harness` owns — a single
  harness is chosen without asking, a numbered list defaults to the
  first, and an invalid pick leaves the default unset so the process
  falls back to its priority order. `--unattended` keeps reading
  `DISPATCH_ENGINE` from the environment.

## 0.58.0

### Added
- `vroxy doctor <workspace>` diagnoses the workspace's dispatch agents in
  one pass — offline, an unhealthy harness (`problem`), or behind the
  pinned release — and asks whether to remove each one (default no).
  Removal uses a `mobile`-scoped token and the new
  `DELETE /api/mobile/v1/workspaces/:id/dispatch/:id` endpoint; `--json`
  prints the diagnosis without prompting.

## 0.57.3

### Added
- The `workspace` argument on every command now also accepts the workspace
  name, case-insensitively, not just the hashid — resolved against the
  workspaces the token holds a seat in, with an ambiguity error when two
  names differ only by case.
- `vroxy completion bash` prints a self-contained bash completion script
  (subcommands, `workspace` names + hashids, per-command flags and
  subactions). `install.sh` writes it under `~/.local/share/vroxy` and
  sources it from `~/.bashrc`.

## 0.57.2

### Changed
- The skills repo moved to `VroxyAI/vroxy_skills` and is now public; the
  installer clones it over HTTPS with no auth.

## 0.57.1

### Added
- The installer is now self-aware on a rerun: `install.sh` tells you
  the CLI is already installed and asks to update it (default yes), then
  detects which coding harnesses are on the box and offers to install
  the vroxy skills into each (default yes, via the `vroxy_skills`
  installer — a sibling checkout is reused, else the shared clone under
  `~/.local/share`), and finally reports any dispatch agents already set
  up before offering to add another.

## 0.57.0

### Changed
- `vroxy login` no longer prompts for an email or password (and the
  `--email` flag and `VROXY_PASSWORD` env are gone). It now runs a
  device-authorization flow: the CLI POSTs `/device/authorize`, prints
  the `/device?code=…` verification link, and then waits for the code
  the web approval page shows — the person signs in and approves in the
  browser, pastes the code back, and the CLI exchanges `device_code` +
  the pasted code for the token. `--mobile` still mints a mobile-scoped
  token the same way.

## 0.56.1

### Added
- `vroxy agents <workspace>` lists every dispatch agent and its status
  in one call — online/offline, version, active harness, `code_root`,
  and any harness `problem` (a broken CLI reads as broken, not blank),
  with the workspace default marked. Reads the new
  `/workspaces/:id/dispatch` endpoint, gated on `dispatch.read`.

## 0.56.0

### Added
- A `mobile`-scoped token path for workspace/room/member management:
  `vroxy login --mobile` mints a mobile token (no `client: cli`, so it
  clears the agent allow-list) and stores it beside the agent token.
  `vroxy workspaces create` / `rename`, `vroxy rooms <ws> create`, and
  `vroxy members <ws> invite` / `role` / `remove` / `revoke` use it.
  Without a mobile token they say `vroxy login --mobile` rather than
  falling back to the agent token, so the agent-token wall stays intact
  — the mobile token is minted by a person, never by an agent.

## 0.55.1

### Added
- Batched asks: a reply may fence several `ask` blocks, and each becomes
  a separate question under the one message (`parse_room_asks`). The
  prose fallback is applied per question, and one malformed block leaves
  the whole reply as text rather than half-stripping it.

## 0.55.0

### Added
- A room can pick which checkout it works in: `/project <name>`
  (aliases `/cd`, `/repo`), bare for the menu with each candidate's
  current branch. One agent already answered many rooms; the checkout
  was the last thing still global to the process, so a box that keeps
  a checkout per branch needed one agent per checkout. Now it needs
  one.
- `PROJECTS` in the unit env file is the allowlist of checkouts under
  `CODE_ROOT` a room may reach — opt-in, so an agent with it unset
  stays on `PROJECT` alone exactly as before. `PROJECTS=*` allows
  every checkout under `CODE_ROOT`. Neither a room nor the server can
  name anything outside it, and revoking an entry releases the rooms
  still pinned to it.
- A run resolves its checkout from the routed frame's `agent.project`
  (that run), then the room's `/project` binding (until changed), then
  `PROJECT`. The frame field is the hook for setting this from the web
  against a `DispatchTarget`; nothing sends it yet, so it is inert
  until the server does.
- Each `(room, checkout)` pair keeps its own harness session, so
  moving a room between trees doesn't blend their context. A full
  `--reset` now clears room sessions for every allowlisted checkout,
  not just the pinned one.
- The heartbeat reports `projects` and `code_root_base` when more than
  one checkout is allowed, so a workspace can offer the list.
  `room_run` reports the checkout the run actually happened in.
- `./install.sh --doctor` names a `PROJECTS` entry that isn't a
  checkout — a typo there would otherwise just silently shorten the
  `/project` menu. `--unattended` carries `PROJECTS` through.

## 0.54.0

### Added
- `vroxy-browser` MCP server: Playwright MCP (navigate, click, type, fill
  forms, snapshot, console, network, screenshots) on headless Chromium,
  registered with every harness on the box by `bin/install-browser-mcp` —
  claude, codex, gemini, amp, copilot, devin and openclaw through their own
  `mcp add`; cursor, opencode, cline and kiro by editing their config file.
  Each run gets an isolated in-memory profile and starts signed out.
  Verified live: claude, opencode, codex, cursor and copilot each opened a
  page, clicked a button and read the result through it.

### Fixed
- `vroxy_cli` carries the agent version again (0.53.0 left it at 0.52.0).

## 0.53.0

### Added
- `vroxy-browser` (`bin/vroxy-browser` → `vroxy_browser.py`): a headless
  Playwright browser any harness can shell out to, so an agent can
  actually LOOK at a page — `shot <url>` (full-page screenshot),
  `text <url>` (rendered text), and `login <magic-link>` (clicks the
  one-time admin login link and persists the session under
  `~/.cache/vroxy-browser`, 0700). The `browser` skill documents the
  magic-link flow and the "look, don't act" boundary.

## 0.52.0

### Added
- Four more harnesses: `cline`, `kiro` (`kiro-cli`), `devin` and
  `openclaw`; `windsurf` is an alias for `devin` (Windsurf has no CLI
  of its own). Kiro and Devin runs are gated on their auth check, so
  a logged-out CLI fails fast instead of waiting on a device login.
  All four are unverified until logged in on this box.
- `/steer` and the room's **Steer** action send a message into the run
  in flight instead of queueing it. Claude runs now take their prompt
  on stdin (`--input-format stream-json`) and keep it open until the
  turn's result, so a steer lands at the next tool boundary. Other
  engines, or a steer after the turn ended, fall back to the front of
  the queue. A steered message is reported `steered`.
- Sub-agents are reported as `agent` progress lines with their type,
  description, the prompt they were spun up with, and a summary when
  done — from Claude's task lifecycle, and from the spawning tool call
  for the other harnesses (closed when the run ends).

### Fixed
- A harness whose `--version` fails no longer reports its error text
  as the version (gemini showed a Node stack trace).

## 0.51.34

### Fixed
- A run whose opencode DB stays locked past the one retry no longer
  falls into the "resume produced nothing" path that deleted the
  room's session; a Stop pressed during the lock backoff now cancels
  the retry instead of letting the whole turn run.
- The lock backoff is jittered so units started together stop
  retrying in lockstep, and a lock that survives the probe is
  re-probed within a minute rather than cached as broken for 15.
- `opencode auth list` reporting 10, 20, … credentials no longer
  matches "0 credentials" and reads as logged out.
- `vroxy_cli` carries the agent version again (it was left at 0.51.31),
  and the room-ask tests pin the engine instead of inheriting the
  box's `DISPATCH_ENGINE`.

## 0.51.33

### Fixed
- Every dispatch unit shares one `~/.local/share/opencode/opencode.db`,
  and at boot they all run `opencode auth list` in the same second
  against a cold disk, so some got `database is locked` and the room
  was told "OpenCode can't run: Error: Unexpected error." until the
  next heartbeat 15 minutes later. The health probe now retries a
  locked database with a short backoff, and a problem that persists
  reads as the whole message (ANSI stripped) instead of only its
  uninformative first line. A run that dies on the same lock before
  producing anything is retried once, keeping its session.

## 0.51.32

### Fixed
- A harness (opencode/cursor/gemini/amp/copilot) run that the stall
  watchdog kills before it emits anything is now retried fresh once
  before giving up — a transient bootstrap or wire stall recovers
  instead of surfacing as "I crashed". When it still produces nothing,
  the failure reads "produced nothing for Ns, so I killed it as wedged"
  instead of an opaque `exited -15 without output` with raw stderr.

## 0.51.31

### Fixed
- `/reset` clears every engine's session file (`feedback_stream_{engine}_{key}`),
  not just claude's.
- A garbage `at` in the restart notice or work spool no longer crashes boot;
  a spool whose `items` isn't a list is dropped.
- `handle_approve` switches to the base branch before writing files, refuses a
  proposal with no usable entries, and commits only the files it applied.
- Inline ship and PR ship commit only their named paths (`git commit -- paths`),
  so unrelated staged work no longer rides along; version files are staged only
  if they exist.
- `worker_loop` re-queues a held message before its delay, so a shutdown during
  the wait no longer loses it.
- `process_stream` queues before `promote_queued`, so a fast-lane message can
  actually jump the queue.

### Added
- Test modules `tests/test_agent_{state,frames,runner,ship}.py` and CLI
  coverage in `tests/test_cli.py` pinning each fix above.

## 0.51.30

### Added
- `meta.quotas` now probes the OpenCode / DeepSeek account too, so the
  engine actually driving the box reports its balance instead of being
  invisible in `/usage`. Reads the DeepSeek key from opencode's
  `auth.json` and hits `api.deepseek.com/user/balance`; the balance
  rides `note` and `plan: "DeepSeek"` (no percentage window, so no
  fake "used %" line).

## 0.51.29

### Added
- A run that dies on a transient transport error (`NGHTTP2_REFUSED_STREAM`,
  "stream closed", connection reset, and the like) now resumes its session
  once instead of cutting the reply short. Account problems (quota, auth,
  billing) are deliberately excluded — those are not the wire flaking out.
  The retry is bounded to one attempt per session so a persistent outage
  can't recurse.

## 0.51.28

### Changed
- `AGENTS.md` now lists the `post_build_clean` skill and the rule that
  runs it at the end of every turn that built or ran docker images, so
  every harness on the box (not only Claude Code) knows to reclaim
  build cache and throwaway images before the ~116 GB shared disk fills
  up.

## 0.51.27

### Added
- The heartbeat now reports disk usage on the box's root filesystem as
  `meta.disk` (`total` / `used` / `free` bytes plus `used_percent`), so
  the fleet view can show which boxes are running out of space. Rides
  under `DISPATCH_TELEMETRY` like the harness inventory — opting out
  erases it server-side, and a read failure reports `error` rather than
  a fake number.

## 0.51.26

### Added
- A `harness.set` cable frame flips the active harness from the web or
  mobile sidebar (no `/harness` room command): same write path — persist
  under `STATE_DIR`, no root, adopt in-process, heartbeat immediately —
  gated on `install_id` so a multi-agent box only flips the one the
  person meant.

## 0.51.25

### Added
- Harness availability is now probed for EVERY installed harness, not
  just the active one. Each harness with a cheap auth check —
  `claude auth status`, `codex login status`, `cursor status`,
  `opencode auth list`, `copilot` via `gh auth status` — reports
  `healthy` / `problem` ("not logged in", "out of quota", …) on the
  heartbeat, so the web/mobile can show which harnesses are actually
  usable. The deep check (`claude doctor`) still runs only for the
  harness in use, because it is too slow to run against all seven every
  fifteen minutes. `/harness` with no argument now prints that status
  table alongside the flip picker.

## 0.51.24

### Changed
- OpenCode now receives room attachments natively: each downloaded
  file (screenshot or document) is passed via `--file`, so the model
  sees the bytes instead of only a path. Codex already attached images
  with `-i`; Cursor/Gemini keep their workspace-dir flags and Claude
  its full-FS Read. Verified the flag matrix on this box: Claude
  2.1.285 has no `--image` (Read tool only), Codex has `-i`/`--add-dir`,
  Cursor has `--add-dir` only, OpenCode 1.18.33 has `--file`.

## 0.51.23

### Added
- **Fallback priority.** When no harness has been pinned with
  `/harness`, dispatch now walks a priority order and runs the first
  engine actually installed on the box, instead of always defaulting
  to `claude`. The default order is `opencode` → `cursor` → `codex` →
  `gemini` → `claude` (claude stays the last resort). `/priority` in a
  dispatch room shows the list (with what's installed and which is
  active) and `/priority <a> <b> …` reorders it — persisted under
  `~/.cache/vroxy-dispatch/`, no root, no restart. A pinned `/harness`
  choice always wins over the priority list. `pi` is deliberately not
  in the list: it has no runner yet (`engine: None`), so it can't be
  selected.

## 0.51.22

### Changed
- Dispatch no longer needs root to install, run, or change. As a
  normal user, `install.sh` now installs a systemd USER unit
  (`systemctl --user`, env under `~/.config/vroxy-dispatch/` at
  `0600`) — no sudo anywhere. `VROXY_DISPATCH_SYSTEM=1` (or running
  as root, e.g. cloud-init) keeps the machine-wide system unit, and
  `install.sh --migrate-system` moves an existing `/etc/vroxy-dispatch`
  install onto a rootless user unit (same install id, so the server
  still resolves the same agent row). The one step a rootless install
  can't do for itself is `loginctl enable-linger $USER` (root, once
  per box) — the installer warns when it's off.
- `DISPATCH_ENGINE` is gone as a runtime env var. The active harness
  comes only from `~/.cache/vroxy-dispatch/engine-<unit>` (or
  `claude`); there is no env fallback left to flip in a root-owned
  EnvironmentFile. `install.sh --unattended` still reads
  `DISPATCH_ENGINE` to seed that file at install time.

## 0.51.21

### Fixed
- Several dispatch units on one box (the main unit, `@holodeck`,
  `@arubamu`, …) no longer share per-process state. The restart
  notice, work spool and update-attempt log are now
  `restart-notice-<instance>.json`, `work-spool-<instance>.json` and
  `update-attempts-<instance>.json` under the state dir, keyed the
  same way as `engine-<instance>`. Before, whichever unit restarted
  first took another unit's "Back up" notice (posting into the wrong
  tenant's room while the real one stayed silent) and could replay
  another unit's interrupted work in the wrong project. Old shared
  files are ignored and expire on their own.

## 0.51.20

### Changed
- Harness choice no longer lives in a root-owned EnvironmentFile.
  `/harness` / `/engine` persist under
  `~/.cache/vroxy-dispatch/engine-<unit>` (the dispatch user owns
  it — no sudo, no restart). `DISPATCH_ENGINE` in the unit env is
  only a first-boot default when that state file is missing.
  `install.sh` seeds the state file instead of appending to the
  env file.

## 0.51.19

### Fixed
- `/harness` on a second install (Holodeck, etc.) now writes
  `DISPATCH_ENGINE` to that unit's own env file. `engine_env_path`
  derives `/etc/vroxy-dispatch/<id>.env` from `VROXY_DISPATCH_UNIT`
  when `VROXY_DISPATCH_ENV_FILE` is unset, and `install.sh` stamps
  the path explicitly. It used to always rewrite
  `/etc/default/vroxy-dispatch`, so a Holodeck flip mutated the
  dogfood unit and did not survive Holodeck's own restart.
- `set_dispatch_engine` still adopts in-process when the env file
  already matches. A Holodeck restart (no `DISPATCH_ENGINE` in its
  file → default `claude`) followed by `/harness cursor` used to
  claim success and keep running Claude, because the *wrong* file
  already said cursor and the no-op path skipped `_adopt_engine`.

## 0.51.18

### Fixed
- Ask buttons on Holodeck (and any agent that never sees connection-scoped
  `transmit`) work again: `room_reply.posted` is also broadcast on the
  tenant AdminFeedbackChannel stream, and agents ignore another install's
  ack via `install_id`. Previously every Holodeck ask parsed fine, wrote
  the prose fallback, then dropped the buttons after the 10s ack wait —
  which looked like a Cursor-only regression because that was the harness
  in use when Holodeck started asking.


## 0.51.17

### Added
- Sessions now log their own growth: every turn writes the turn count and
  age to the dispatch log, with a warning as a session nears the turn
  limit (and another right before it retires), so a session that is about
  to be cleared mid-conversation is visible beforehand. Retirement logs
  its final turn count and age, and `--sessions` lists each stored
  session with its turns and age.

## 0.51.16

### Added
- A finished room run now reports the GitHub work it created — commits
  (`git log --since`), PRs and issues (`gh pr/issue list`, when `gh` is
  installed and authed) — so the workspace can link them under the run
  summary. Best-effort: a missing repo or an unauthenticated `gh` just
  means no links, never a lost answer.

## 0.51.15

### Changed
- The installer now tells you where the agent logs after it starts —
  the file (`~/.local/share/vroxy/log/dispatch-<id>.log`) and the
  systemd follow command — so a `curl | bash` install isn't left
  wondering where its output went.

## 0.51.14

### Fixed
- The "no coding CLI" hint prints the actual instance id in the env
  path and restart command (`/etc/vroxy-dispatch/phleet.env`,
  `vroxy-dispatch@phleet.service`) instead of a literal `<id>`.

## 0.51.13

### Changed
- `install.sh` shows the workspace's existing agents (name + connected
  status, read from `/api/v1/whoami`) before asking for an agent name,
  and warns when the chosen name is already registered — instead of
  letting the server silently rename a duplicate to "Dispatch 2".

## 0.51.12

### Changed
- The API-token prompt is now masked (`*` per keystroke) instead of
  silent — a pasted token is visibly received, so it doesn't get pasted
  twice and refused as a doubled key.
- The default-project prompt looks at what's actually under the code
  root: one folder becomes the default, several get a numbered list
  (monorepo), and none falls back to a free-form name — instead of
  guessing `vroxy_web`.
- A box without npm is warned before the CLI suggestions and offered
  `nodejs + npm` (default Yes), since most coding CLIs are npm packages
  and `npm install -g …` otherwise dies with "command not found".

## 0.51.11

### Added
- `install.sh` now says so when a box has no coding CLI to drive. After
  installing a dispatch agent it checks for the harnesses vroxy_dispatch
  supports (Claude Code, Codex, OpenCode, Gemini, Copilot, Cursor) and, if
  none are present, prints each with its one-line install command and how
  to point `DISPATCH_ENGINE` at the one you chose — instead of an agent
  that silently refuses to answer.

## 0.51.10

### Added
- A workspace can now pick the model an agent runs. The `agent` block of
  every routed frame carries a `model` (`provider/model` form); opencode
  runs it via `--model`, so an operator can switch providers or models
  from the web without touching the box. Blank means the harness default.

## 0.51.9

### Added
- The heartbeat now reports `code_root` (the checkout this instance
  works in), so the workspace can show where each agent's code lives.
- `room_reply` now carries `install_id`, so the server posts the reply
  as the agent's own name rather than the shared dispatch bot.

## 0.51.8

### Added
- `install.sh --doctor` — a config health check over every installed
  instance. It flags the misconfigurations that only surface later: a
  `VROXY_INSTALL_ID` shared between two agents (two processes, one room),
  a `VROXY_DISPATCH_UNIT` that points at another instance (self-update
  restarting the wrong unit), a `CODE_ROOT`/`PROJECT` that doesn't
  resolve, a missing token, duplicate agent names, and a unit that isn't
  running — each with the exact fix. Exits non-zero when anything is
  wrong. `--list` now also shows each instance's agent name and project.

## 0.51.7

### Added
- `install.sh --dispatch` now supports a second agent in the SAME
  workspace. A second run used to hardcode the instance id to the
  workspace slug and offer only "overwrite", so adding a second project
  meant hand-copying an env file — which is how two agents ended up
  sharing one `VROXY_INSTALL_ID` and one room. A collision now offers
  "add a second agent" and prompts for a distinct instance id (default
  `slug-agentname`), overwrite remaining the explicit other option.

## 0.51.6

### Fixed
- Two dispatch agents on one box no longer both answer every room
  message. Local agents all hear the same tenant channel, and `_is_ours`
  matched on the agent's `kind` (engine) — so two same-engine agents
  (e.g. two Claude instances) each saw the other's frame as their own.
  It now matches on `install_id` first, falling back to `kind` for frames
  that predate it, and to "answer it" when there is no agent block.

## 0.51.5

### Added
- A single-project install now works like a multi-project one. If
  `CODE_ROOT` points straight at the repo (its `.git` is right there),
  dispatch lifts it: `CODE_ROOT` becomes the parent and `PROJECT` the
  repo's name, so `CODE_ROOT/PROJECT` no longer resolves to `repo/repo`.
  `install.sh` does the same detection at the prompt instead of warning,
  and `resolve_project` covers both shapes in one place.

## 0.51.4

### Fixed
- `install.sh` now catches a code root pointed INTO the repo. The prompts
  read "the PARENT folder that holds your repos" + "the repo folder's name
  under that root", and if `code_root/project` isn't a real directory the
  installer warns and asks before wiring it up — instead of the agent
  crashing later in the room with `FileNotFoundError: CODE_ROOT/brev72true
  not found at '…/brev72true/brev72true'`.

## 0.51.3

### Fixed
- `install.sh` prompts no longer choke on paste: a terminal with
  bracketed paste on wraps pasted text in `ESC[200~ … ESC[201~`, which
  bash's `read` builtin doesn't unwrap — so a pasted host or token landed
  in the variable as raw escape sequences and the token check died right
  after. Prompts now read through `read_prompt`, which disables bracketed
  paste for the read and strips the markers as a backstop, and a trap
  restores the terminal if a silent (`read -s`) prompt is interrupted.

## 0.51.2

### Fixed
- opencode runs now report their model: the JSON stream omits it, so
  the runner passes `--print-logs`, drains stderr on a thread (a verbose
  harness can't deadlock the pipe), and reads the model off the
  `llm runtime selected` line. The run summary and heartbeat now say
  `deepseek-v4-pro` instead of going blank.

## 0.51.1

### Changed
- A finished run no longer posts a separate summary line into the room
  — the tokens/cost/model already ride the `room_run` action into the
  run's work log, and the extra line read as a second notification for
  the same answer.

## 0.51.0

### Added
- `room.reorder` — the server can now hand dispatch an ordered list of
  queued message hashids and dispatch rebuilds its in-memory queue to
  match. `apply_queued_reorder` only reorders queued ROOM tasks: the
  in-flight one is already off the queue, and non-room work (feedback /
  approve) keeps its exact position.

## 0.50.1

### Changed
- Every log line now carries the live harness — the dispatch log
  prefix reads `[engine] [task]`, so a line from a tool call, a
  heartbeat or a reply says which `DISPATCH_ENGINE` produced it.

## 0.50.0

### Added
- A run now ends with a compact summary line in the room: engine, model
  (when the harness reports one), tokens, cost and duration, flagged
  when it failed. opencode/gemini/amp/cursor now also report their
  tokens and cost — opencode's `step_finish` frame carries them, and
  `run_harness_streamed` sums per-step usage into one result event the
  DispatchRun row already read.

## 0.49.1

### Fixed
- Flipping the engine kept reporting the previous harness's model: a
  harness like opencode never puts its model in the stream, so the
  heartbeat's model stayed at whatever the last claude/cursor run
  served. `_adopt_engine` now clears the last-seen model on a flip, so
  the admin page no longer says "claude" while running opencode.
- `vroxy_cli/version.py` and `pyproject.toml` now track `AGENT_VERSION`
  again — they were left on 0.48.3 when 0.49.0 shipped.

## 0.49.0

### Changed
- Flipping the engine (`/engine <name>`) no longer restarts the
  process: `set_dispatch_engine` adopts the new engine in-process
  (`DISPATCH_ENGINE` is read at call time everywhere), and the flip
  sends the heartbeat immediately so the server moves the agent row to
  the new kind instead of waiting for the next beat. A self-update
  still restarts, since new code has to load.

## 0.48.3

### Fixed
- `/engine opencode` crashed with "`opencode` is not on PATH" on a box
  where it was installed: OpenCode's installer puts the binary in
  `~/.opencode/bin` and adds that to `~/.bashrc`, which the systemd
  unit never reads. Every harness binary now resolves through one
  helper — `<NAME>_BIN` → PATH → `~/.local/bin`, `~/.<name>/bin`,
  `~/bin`, `/usr/local/bin` — for both running a turn and the
  heartbeat's harness inventory.

## 0.48.2

### Fixed
- `install.sh` on a bare Debian/Ubuntu box (no `python3`, or python
  without `python3-venv` / pip) now installs the packages itself when
  running as root or with passwordless sudo, then continues — instead
  of dying with a hint the operator has to copy-paste. A machine
  without apt still gets the same named fix command as before.
- `tests/docker_install_doctor.sh` runs `./install.sh --cli` end to
  end inside a fresh `ubuntu:24.04` container for three cases: bare
  image, python3 only, and python3+venv already present. Unit tests
  cover the new toolchain helpers with `VROXY_INSTALL_NO_APT=1`.

## 0.48.1

### Fixed
- `install.sh` on a fresh Debian/Ubuntu box: when `python3 -m venv`
  failed for want of `ensurepip`, it left a `.venv/bin/python` behind,
  and the next run trusted it and died on "No module named pip". A venv
  now counts only if `python -m pip` works in it; a half-made one is
  removed and rebuilt, and a failure names the exact package to install
  (`sudo apt install python3-venv python3-pip python3.X-venv`, or the
  dnf / apk / brew equivalent).
- `install.sh --cli` no longer claims "externally managed" when python3
  simply has no pip; it says so and uses its own venv.
- `install.sh` can be sourced by tests without running (`tests/test_install.py`).

## 0.48.0

### Added
- Dispatch updates its own checkout from a release. `update.requested`
  ("Update now" at `/w/…/dispatch`) acts only when `agent.install_id`
  matches this install, and waits for the running task to finish.
  `DISPATCH_AUTO_UPDATE=1` (default off) applies patch/minor releases
  from the `version.current` frame while idle — never a major, and each
  release sha at most once. `git fetch` + `git merge --ff-only <sha>` to
  exactly the pinned commit, with replace objects, grafts, hooks,
  fsmonitor, submodule recursion and auto-gc disabled. Refused on a
  dirty tracked file, a detached HEAD, a sha not on `origin/<branch>`, a
  non-fast-forward, any `refs/replace/*`, local filter/merge drivers, or
  another process holding the checkout's update lock. HEAD is re-checked
  against the sha after the merge. Changed dependencies install into a
  staging venv first and are swapped in only on success; a failure
  leaves the live venv alone and rolls the code back. The outcome goes
  to the server as `update_result` (with `agent.install_id` /
  `meta.install_id`, reason scrubbed and capped at 300 characters),
  then the existing self-restart path runs.
- The `vroxy` CLI sends `X-Vroxy-Client: vroxy-cli/<version>` and, when
  the server's `X-Vroxy-Client-Latest` is newer, prints one line to
  stderr at most once a day (remembered in `update-notice.json`, 0600).
  A malformed header is ignored.

### Changed
- `requirements.txt` pins `websockets==13.1` with every published
  sha256 (`pip` now requires hashes), and the `dispatch` extra pins the
  same version.
- The CLI version (`vroxy_cli/version.py`) and `pyproject.toml` now
  carry the same number as `AGENT_VERSION` (they were 0.35.0 / 0.45.2);
  a test keeps the three in step.

## 0.47.0

### Added
- `vroxy errors|usage|visitors|targets <workspace>` — read client
  errors, plan usage, visitors and dispatch targets (vroxy_web ≥ 2.221.0).
- `vroxy login` mints an `agent`-scope token (`client: "cli"`) instead
  of a phone session, and retires the previously saved token once the
  new login succeeds.

### Changed
- `vroxy logout` revokes the token on the server before deleting the
  local file.
- Removed `members invite|role|remove|revoke`: an agent surface must not
  widen its own reach. `members list` stays. The server refuses those
  calls for agent tokens anyway (`agent_token_refused`), and the room
  prompt says that refusal is by design.

## 0.46.5

### Fixed
- The `/clear` / `/reset` / `/new` reply now names the message it
  answers (`reply_to`), so the room settles that message's
  "Working…" badge instead of leaving it spinning forever.

## 0.46.4

### Added
- **Room agent → operator mobile API.** The room prompt now tells the
  harness to use the `vroxy` CLI for live workspace data (rooms,
  chats, docs, members, tools). Same API as the phone; gated on the
  token owner's seat and capabilities — not a new permission surface.
- **`vroxy search <workspace> "…"`** — room-message search across
  joined rooms (`GET …/rooms/search`).
- **`vroxy chats <workspace> list|show`** — visitor support chats,
  including `--q` once the matching mobile endpoint ships.

### Fixed
- CLI requests identify as `vroxy-cli/<version>` so Cloudflare stops
  1010-banning Python-urllib's default User-Agent.

## 0.46.3

### Added
- **`/login [claude|cursor|codex]`** — start a harness OAuth / device
  login from the room. Bare `/login` offers a RoomAsk of the three.
  Claude prints a URL then asks for the browser code via a text
  RoomAsk (paste from phone/watch). Cursor posts a deep-link URL and
  polls until the browser finishes. Codex posts the OpenAI device URL
  **and** the one-time code (enter it on the site, not back here).
  `/login cancel` aborts an in-flight login. Codes waiting for Claude
  are claimed off the work queue so they never sit behind a build.

## 0.46.2

### Changed
- Bare `/engine` / `/harness` now posts a RoomAsk of the other available
  harnesses (tap on web / phone / watch) instead of a prose list. A tap
  posts the engine slug as the message body; that bare slug is now
  recognized as a flip the same way `/engine <name>` is.

## 0.46.1

### Changed
- The `ask` block guidance now says one of the surfaces drawing those
  buttons is Will's Apple Watch — first six options, labels truncated
  past ~60 characters — so keep labels wrist-sized and put the detail
  in the prose. (vroxy_web 2.215.41 + vroxy_mobile 1.67.13 mirror an
  open question to the watch and answer it with one tap.)

## 0.46.0

### Added
- **`/engine` / `/harness`** — show the current `DISPATCH_ENGINE` or
  flip it (`/engine claude`, `/engine cursor`, …). Rewrites the unit
  EnvironmentFile and schedules the same delayed restart self-update
  uses, so a bare `systemctl restart` never kills the mid-reply
  harness. Aliases: `claude_code` → `claude`, `cursor-agent` →
  `cursor`, `copilot` → `copilot_cli`.

## 0.45.2

### Added
- **Drop from the agent queue** — `room.drop` removes one still-queued
  task from the in-memory work queue (and clears any hold on it). The
  room message stays; the agent never starts it. Distinct from pause
  (re-queues) and kill (stops a live process).

## 0.45.1

### Fixed
- Room system prompt: once the covering tests pass, ship in the same
  turn — do not ask whether to ship, and do not leave green work
  behind an `ask` block. The old "Do NOT commit unless asked" line
  was overriding the workspace ship-always rule and parking finished
  fixes.

## 0.45.0

### Improved
- **Room screenshots reach every harness.** Downloads still land under
  `~/.cache/vroxy-attachments`, but Codex now gets them via `-i` (plus
  `--add-dir` for the cache folder), Cursor via `--add-dir`, and Gemini
  via `--include-directories` — so a photo is not just a path the model
  might fail to open outside the repo. Prompt wording is engine-agnostic
  instead of "Read tool"-only. Claude already had full-FS access.

## 0.44.0

### Added
- **Fast lane / Run now** — `room.promote` jumps a queued message to
  the front; a `fast_lane` room.message (from `/now`) answers in
  parallel on a fresh non-resuming session when the main lane is
  busy, so a short question does not wait behind a build.

## 0.43.0

### Added
- **Account quotas on the heartbeat** — `meta.quotas` carries remaining /
  limit windows for Cursor, Codex, and Claude (when signed in), probed
  from the same private HTTP endpoints the vendor apps use. Cached
  5 minutes. No email / user id / tokens ever leave the box. Powers
  the account-limits section of `/usage` on vroxy_web.

## 0.42.0

### Improved

- **OpenCode and Gemini stream parsers match real CLI output.**
  OpenCode tools land as `Read(…)` with args from `part.state.input`
  (not the whole state blob); Gemini reads `init` / assistant
  `message` / `tool_use` (`tool_name` + `parameters`) / `result`
  instead of the Claude shape. Gemini argv now passes `--skip-trust`
  so headless runs outside a trusted folder actually emit
  stream-json; OpenCode gets `--auto` so tool prompts cannot hang
  a room turn. OpenCode is marked verified from a live run on this
  box; Gemini stays unverified until a successful turn (API key).

### Added

- **`restart_dispatch` skill mirrored under `.agents/skills/`** so
  OpenCode / Amp / Gemini workspace skill roots find it, not only
  Claude Code. `AGENTS.md` states the skill applies to every
  `DISPATCH_ENGINE`.

## 0.41.0

### Added

- **`restart_dispatch` skill** under `.claude/skills/`, plus an
  `AGENTS.md` that points at it. A bare `systemctl restart` from
  inside a room turn kills the harness mid-reply; the skill arms a
  delayed `systemd-run` timer outside the cgroup instead (same path
  `schedule_restart` already uses for self-update). The room system
  prompt now tells the agent to use that skill when it must reload.

## 0.40.0

### Improved

- **Cursor tool and thinking lines read as room progress, not
  stream noise.** `shellToolCall` / `readToolCall` become `Shell` /
  `Read` with the path or command in parentheses; thinking deltas
  coalesce into one trail line instead of one per token fragment.
  Progress also recognises cursor's camelCase arg keys
  (`path`, `globPattern`, `workingDirectory`).
- **`room_status` names the harness and model.** Every queued /
  working frame carries `engine`, `agent_version`, and `model` when
  known, so the room can show "Working… · Cursor Agent · Auto"
  before the first tool call. A mid-run model discovery re-sends
  working with the real name.

## 0.39.0

### Added

- **`DISPATCH_ENGINE=cursor` drives `cursor-agent`.** Verified against
  a real logged-in run on this box, not written from `--help`: tool
  calls, thinking, resume across turns and token counts all captured
  from the live stream. Three things differ from the Claude shape and
  are handled rather than assumed — thinking is its own top-level
  event, a tool call arrives as `tool_call` wrapping ONE key that
  names the tool (`shellToolCall`, `editToolCall`, …), and the usage
  keys are camelCase, so they are translated into the shape Rails
  writes a `DispatchRun` from. Left untranslated every cursor run
  would report zero tokens. The prompt is POSITIONAL (`-p` is the
  print flag, not the prompt flag) and `--resume` takes an optional
  value, so the prompt goes last or the session id eats it.
- `cursor-agent status` is its health probe, so a lost login is
  reported into the room like any other broken harness instead of
  going quiet.

### Fixed

- **The answer a streamed harness returns is the prose after the last
  tool call.** Prose before one is narration the room has already been
  shown as a trail line, so repeating it in the reply said everything
  twice — cursor's `result.result` is every text block concatenated,
  which came back as "I'll read notes.txt and reply with its first
  word.ALPHA". A run that ends ON a tool call still returns its last
  prose rather than nothing.

## 0.38.0

### Fixed

- **A run that dies mid-turn now says so.** Codex reports why a turn
  failed in an `error` event and in `turn.failed.error`; both were
  dropped. The room got the last narration line — "the tests are
  running" — as if it were the finished answer, or `codex exited 1
  with no output`, which names the one thing the reader already knew.
  Both now carry the actual reason.
- **A thread that did work survives a failed turn.** The thread id was
  discarded whenever a turn failed, so a run that made forty tool
  calls and then hit a credit wall left nothing to resume; the next
  message started from scratch. Only a run that produced nothing is
  dropped now. Same fix in all three runners.
- **`/stop` reaches a codex run.** `run_codex_streamed` never
  registered its process, so a stop request had nothing to kill.
- **Being logged in is not being able to work.** `codex login status`
  answers "Logged in using ChatGPT" and exits 0 while every turn comes
  back "Your workspace is out of credits." A turn refused for an
  account reason now marks the engine unhealthy until one succeeds,
  and that reason reaches the heartbeat instead of a green light.
  `out of credit` / `add credits` / `billing` join the hints.

## 0.37.0

### Added

- **Four more harnesses can be driven, not just detected.**
  `DISPATCH_ENGINE` now takes `gemini`, `opencode`, `amp` and
  `copilot_cli` alongside `claude` and `codex`. They share one loop
  (`run_harness_streamed`) and differ only in argv, where a session id
  comes back, and how an event maps onto our normalised
  `{tool_use, text_delta, thinking, result}`. All four resume, and all
  four inherit 0.36.0's turn/age retirement.
- `KNOWN_HARNESSES` marks those four with the engine that runs them.
  `aider`, `pi`, `cursor` and `goose` stay detect-only — Aider has no
  resumable session id in the shape these runners need.

### Verified, and not

- **`copilot_cli` was run end to end on this box** — it rides the
  machine's `gh` credential. Proof of resume rather than an assertion
  about it: a second turn answered "what word did I ask you to reply
  with a moment ago" correctly, kept the same session id, and Copilot's
  own cumulative `premiumRequests` went 1 → 2 on the one session.
  Note it bills per run.
- **`gemini`, `opencode` and `amp` have never executed here** — there
  are no provider credentials on this box, and Gemini fails closed with
  "set an Auth method… GEMINI_API_KEY". Their argv and parsers come
  from the installed binaries' `--help`, not from a run. Their specs
  carry `verified: False` and a test asserts only `copilot_cli` claims
  otherwise, so nothing can quietly start pretending.
- Amp's parser is the Claude one, and that is evidence rather than
  hope: Amp's own help calls `--stream-json-thinking` a "non-Claude
  Code extension" and documents piping `.message.content[]`.
- Copilot's tool calls are read from the complete
  `assistant.message.toolRequests`, never from `assistant.tool_call_delta`
  — those carry partial argument fragments (`{"comma`, `nd": "c`) and
  parsing them would produce garbage calls. A test pins that.
- The OpenCode parser tries the Claude shape first and falls back to
  plain text, so an unexpected event degrades to narration rather than
  a dropped turn.

## 0.36.0

### Added

- **Sessions retire themselves.** Dispatch stored one Claude session id
  per room and `--resume`d it forever — 464 resumes against 3 fresh
  starts in the current log, across reboots, because the id lives in
  `~/.cache/claude-chat/` rather than memory. Measured cost: cache-read
  tokens per turn went from **0.5M on a fresh session to 32.8M a day
  later**. That figure is the sum across a turn's API round trips, not
  the context size — the CLI compacts internally so it never overflows,
  it just sits near the cap, and every tool call in the turn re-reads
  it. A session is now retired after `VROXY_SESSION_MAX_TURNS` (40) or
  `VROXY_SESSION_MAX_AGE_HOURS` (12), whichever trips first; 0 disables
  either. State lives in a `.meta` sidecar beside the id.
- A session id written before the sidecar existed reads as zero turns,
  so without adoption the longest-lived sessions would be exactly the
  ones that never retire. An unreadable or missing sidecar is adopted
  at first sight and the limits apply from there.
- `clear_sessions` takes the sidecar with the id. Leaving it behind
  would hand a brand-new session the retired one's turn count.

### Note

A `/reset` issued from inside a turn cannot clear that turn's own
session — the id is written back when the run finishes. `/reset` works
because the room handler runs it outside the Claude run.

## 0.35.0

### Added

- **`room_run` reports the model.** The heartbeat already said which
  model answered; a finished run did not, so reading a run back weeks
  later told you the harness but never what drove it. Rides the same
  `DISPATCH_TELEMETRY` opt-out as the heartbeat's copy — turning
  telemetry off has to mean the data stops existing, not that one
  surface keeps reporting it.

## 0.34.0

### Fixed

- **An armed restart no longer kills work that started during its
  delay.** `schedule_restart` arms a `systemd-run` timer 5s out, and
  the worker kept dequeuing in that window — so a message that arrived
  inside it ran for seconds and was killed mid-tool-call, and the next
  process redid it from nothing. Happened on 2026-09-16 to a message
  asking about this exact behaviour. The worker now holds new work once
  a restart is scheduled and leaves it queued for the spool.

### Added

- **A restart says what it interrupted.** The spool marks the in-flight
  task with the status and elapsed time, and the next process posts
  `⏸ A restart interrupted me while I was …` into the room that asked,
  threaded under the original message. A killed run used to be a
  silence on the room's side.
- **`./install.sh --migrate-legacy [ID]`** moves a pre-template
  `vroxy-dispatch-feedback-agent.service` onto the template unit. It
  refuses to guess the agent NAME: the legacy unit predates
  `VROXY_INSTALL_ID`, so the server matched it as "the workspace's only
  local agent", and once it sends an id the row is adopted only on an
  exact name match — a blank name creates a SECOND agent and strands
  the original's room and history.
- **`--list` and `--update` see a legacy unit.** `instances()` reads
  `/etc/vroxy-dispatch/*.env`, which a pre-template install has none
  of, so `--list` reported an empty box while an agent ran on it and
  `--update` never restarted it.

## 0.33.0

### Changed

- **`vroxy_cli` merged in — one repo, one installer, two programs.**
  `install.sh` now installs the `vroxy` CLI and then asks whether this
  machine should also run a dispatch agent, so a laptop gets the CLI
  without anything privileged happening. `--cli` and `--dispatch`
  install one half. The CLI stays dependency-free (websockets sits
  behind a `dispatch` extra) and falls back to its own venv when the
  system python is externally managed, which PEP 668 makes the norm on
  current distros. `feedback_agent.py`, `requirements.txt` and
  `install.sh` keep their root paths, so a `git pull` on an existing
  systemd install is uneventful.
- The repo is now `VroxyAI/vroxy`. GitHub redirects the old name.
- One version number across the CLI, the agent, and the package.

### Fixed

- **`curl … | bash` actually works.** Piped, there is no script on disk,
  so `BASH_SOURCE` resolved to the caller's current directory and every
  `$HERE/...` path pointed at whatever folder they were standing in —
  `pip install "$HERE"` would have tried to install that. The installer
  now detects it has no checkout, clones one into `~/.local/share/vroxy`
  (`VROXY_HOME`), and re-execs inside it. `--help` reads the same path
  rather than a `BASH_SOURCE` that does not exist there.
- **The piped installer can actually ask the dispatch question.** Under
  `curl | bash`, stdin IS the script, so the prompt would have read the
  remaining script bytes and skipped the one question the installer
  exists to ask. Bootstrap now re-execs with stdin reattached to
  `/dev/tty` when a controlling terminal exists, and falls back to the
  CLI-only path when one does not (cloud-init, CI, a Dockerfile).
  Openability is tested by opening it — `[[ -r /dev/tty ]]` passes on
  the device node even with no controlling terminal, and the failed
  redirect took the whole install down with it.
- A virtualenv that fails to build is removed rather than left half-made
  for the next run to trip over, and says `apt install python3-venv`,
  which is the actual cause on Debian.

## 0.32.0

### Added

- The heartbeat reports `meta.model` — the model the CLI actually used
  on the last run, captured from the stream's `assistant` events
  rather than read from config. Config says what was asked for; the
  stream says what answered, and an alias like `opus[1m]` only
  resolves at run time. Rides under `DISPATCH_TELEMETRY` with the
  harness inventory and hostname, so opting out erases it server-side.
- It follows that the value is absent until the first run of a
  process. That is deliberate: reporting a configured name that never
  ran would be a guess dressed as a fact.

## 0.31.0

### Added

- The heartbeat now reports `meta.hostname` (`socket.gethostname()`),
  so the room can say which box a run is on next to which harness is
  driving it. It sits inside the `DISPATCH_TELEMETRY` branch with the
  harness inventory — it names somebody's machine, so the opt-out has
  to take it too, and on the server an opt-out erases the stored value
  rather than freezing it.

### Fixed

- `AGENT_VERSION` was left at `0.29.1` when 0.30.0 shipped, so every
  heartbeat under-reported its own version and the admin showed a
  build that wasn't running. Now `0.31.0`.

## 0.30.0

### Added

- **`./install.sh --unattended`.** The interactive path is six `read
  -rp` prompts deep, so nothing could install dispatch without a
  terminal — which made a cloud image impossible. The new flag takes
  `VROXY_TOKEN` (required), `VROXY_HOST`, `CODE_ROOT`, `PROJECT`,
  `VROXY_AGENT_NAME`, `VROXY_INSTANCE_ID` and `DISPATCH_ENGINE` from
  the environment and never from argv, which is world-readable. It
  still verifies the token against `/api/v1/whoami` before writing
  anything. Used by `vroxy_infra`'s cloud-init.

### Fixed

- **Reinstalling a workspace minted a new `VROXY_INSTALL_ID`.** The
  comment above it said "generated once and never regenerated", but
  overwriting an existing install wrote a fresh one, orphaning the
  agent row, its room and its history on the server. The env file is
  now read back for an existing id first. This mattered little for a
  hand-run installer and matters a lot for cloud-init, which re-runs
  on every boot.

### Changed

- Env-file writing moved into `write_env_file`, shared by the
  interactive and unattended paths so the two cannot drift.

## 0.29.1

### Fixed

- **`install.sh` couldn't install.** `ensure_venv` ran the venv's
  `pip` script, whose shebang hardcodes the absolute path of the venv
  that CREATED it. A checkout whose `.venv` was copied from elsewhere
  (this box's came from `ctovibe_dispatch`) has a `pip` that cannot
  execute at all — `required file not found`, naming a directory that
  no longer exists. Now `python -m pip`, which has no shebang to
  break.
- **`--list` reported "Nothing installed yet" over a running
  instance.** `ENV_DIR` is `0750 root:root` because the env files
  hold workspace tokens, so an unprivileged `find` read nothing and
  the error was swallowed by `2>/dev/null`. It reads the directory
  under `sudo -n` now — listing instance names isn't privileged,
  reading the files is.

## 0.29.0

### Added

- **An operator can hold queued work, and stop a run that has already
  started.** The server sends `room.pause` / `room.resume` /
  `room.kill`; this process acts on them, because the work queue lives
  in ITS memory and the server cannot reach into a queue it does not
  own.
- **A held item is re-queued at the BACK, never dropped.** Pausing is
  a request to wait, not to discard, so the answer still arrives when
  it is released. Re-checked every `PAUSED_REQUEUE_DELAY_SECONDS` (5),
  well under `STALL_SECONDS` so a queue of held work never reads as a
  wedged process.
- **A stop keeps the Claude session id, which is what makes it a pause
  rather than a discard.** A killed run exits non-zero, and the normal
  path only persists the session id when the run did NOT fail — so
  without this, every "resume" would have silently started a fresh
  session with no memory of the work. `run_claude_streamed` now writes
  the id on a deliberate cancel too.
- A stopped run posts nothing. It is held and re-queued instead, so
  resuming answers the question rather than apologising for a crash
  that the operator asked for.

### Changed

- `cancel_key` is the LAST parameter on `run_claude_streamed`,
  `run_codex_streamed` and `run_agent_streamed`. `run_agent_streamed`
  forwards positionally, so a parameter inserted anywhere else shifts
  `allow_resume` into it — there is a test asserting the position.

## 0.28.0

### Fixed

- **The working log in the web showed the same line over and over.**
  `_progress_line` took `value.splitlines()[0]` — the first line of a
  tool's command — and nearly every command opens by `cd`-ing to the
  checkout, so a whole session rendered as
  `Bash(cd /home/ubuntu/code/vroxy/vroxy_web)` repeated, with the
  actual work discarded. The terminal log was right the whole time
  because it already went through `_one_line`; only the room trail
  was lying.
- It now squashes the WHOLE value onto one line through that same
  helper, so the two surfaces can't disagree about what ran. The
  existing test asserted the broken behaviour — it was green for the
  wrong reason — and has been rewritten alongside a regression case
  built from two real `cd`-prefixed commands that used to render
  identically.

## 0.27.0

### Added

- **`DISPATCH_TELEMETRY=0` turns the harness inventory off.** On by
  default. When off the probe never runs — no subprocesses at all —
  and the heartbeat sends `meta.telemetry: false`, which makes the
  server DELETE the inventory it already holds rather than freeze it.
  A heartbeat that just says nothing is still read as an older build
  and keeps its last inventory; the explicit false is what
  distinguishes "I opted out" from "I can't tell you". Status,
  project, engine, version and install id are unaffected — those are
  what make the agent reachable, not observations about the host.

## 0.26.0

### Added

- **Every `room_run` names the engine that produced it.** The server
  stamps it on the `DispatchRun` row rather than looking it up
  through the agent, so per-harness cost and token numbers stay true
  after someone flips `DISPATCH_ENGINE` — that flip moves the agent
  row, and without this every past run would re-attribute itself to
  the new engine.

## 0.25.0

### Added

- **Pi joins the detected harnesses.** OpenCode was already in the
  probe from 0.24.0, versions included; `pi` was not. Both are
  detected and version-reported, neither is drivable yet — writing a
  runner means learning a CLI's headless event stream from the real
  binary, and neither is installed on this box.
- A test asserts no two known harnesses share a binary name, which
  would report one install twice.

## 0.24.0

### Added

- **Reports which coding CLIs are installed on this box.** The
  heartbeat carries `meta.harnesses`: Claude Code, Codex, Gemini,
  GitHub Copilot CLI, Aider, OpenCode, Cursor Agent, Amp and Goose,
  each with its `--version` and a flag for the one this instance
  actually runs. The server stores it on the agent row, so
  "what could this checkout be driven with?" is answerable from
  `/admin/mgmt` without shelling in.
- A CLI that resolves but will not report a version is still listed
  without one — installed-but-broken is a different problem from not
  installed, and flattening the two into "absent" hides the one worth
  fixing.
- The probe is cached for 15 minutes rather than run on every 20s
  heartbeat, and refreshes on that timer so a CLI installed while
  dispatch is running turns up without a restart. It runs in a thread:
  a slow `--version` must never stall the socket, and a full sweep of
  every known harness stays well inside `STALL_SECONDS` — asserted by
  a test rather than assumed.
- `<ID>_BIN` overrides are honoured, so a CLI installed off PATH is
  found the same way `CLAUDE_BIN` and `CODEX_BIN` already work.

## 0.23.0

### Added

- **The heartbeat reports `meta.engine`.** The server keys the agent
  row on it, so a `DISPATCH_ENGINE=codex` instance registers as a
  `codex` DispatchAgent rather than as Claude Code — that is what
  makes it @-mentionable under its own name in a room.
- **Work addressed to another engine is left alone.** Every local
  agent in a workspace subscribes to the same tenant channel, so a
  box running one Claude instance and one Codex instance sees each
  room message twice and, before this, both would have answered. The
  server already named the agent it routed to; `_is_ours` reads that
  kind and returns early when it is not this engine's.
- A frame carrying no agent block is still answered, so an older
  server does not go silent against a newer dispatch.

## 0.22.0

### Added

- **OpenAI's Codex CLI as a second engine.** `DISPATCH_ENGINE=codex`
  runs `codex exec --json` instead of `claude -p`; `claude` stays the
  default and nothing changes for an existing install. An
  unrecognised value raises rather than falling back, so a typo can't
  quietly run the other model.
- `run_codex_streamed` mirrors `run_claude_streamed` exactly — same
  signature, same normalised events (`tool_use` / `text_delta` /
  `thinking` / `result` / `stalled`), same `STALL_SECONDS` kill, same
  stale-session retry, same return of the final answer. The progress
  trail, room reply and proposal flow needed no branch; the only
  place that knows there are two engines is `run_agent_streamed`.
- Codex's stream is mapped from what it actually emits, verified
  against real runs: `thread.started` carries the resumable
  `thread_id`, `item.started`/`item.completed` carry an `item.type`
  (`command_execution` announced on START so the room sees a command
  as it runs, `agent_message`, `reasoning`), and `turn.completed`
  carries usage. An item kind this build predates is reported under
  its own name rather than dropped.
- The LAST `agent_message` is the answer — Codex has no `result`
  event, and joining every message would repeat the narration the
  trail already showed.
- `cost_usd` is null for Codex: it bills the signed-in plan and
  reports no per-run price, so there is nothing honest to put there.
- stdin is `DEVNULL` for Codex runs — it reads stdin when it is
  attached, which under a service manager is a way to hang.

## 0.21.0

### Removed

- **Dispatch no longer claims to be typing.** `room_typing_forever`
  kept a human "someone is composing a reply" indicator alive for the
  length of every run. A bot has the queued/working badge, the live
  progress trail, and an elapsed clock to say it is busy; borrowing
  the human signal claimed a presence it doesn't have.
- The server drops the frame too, so an older dispatch build stops
  showing it the moment vroxy_web 2.95.0 is deployed rather than
  waiting for the agent to update.

## 0.20.0

### Added

- **Editing a message that is still queued updates the queued task.**
  Press up, fix the typo, and the agent reads what you meant rather
  than what you first sent. The server sends `room.message.edited`
  only while the run is still queued, and `apply_queued_edit` rewrites
  the matching item, rebuilding the queue in order so nobody's
  conversation gets reordered.
- Once a run is in flight the edit is ignored on purpose: Claude is
  already reading the old words, and swapping them would be a lie
  about what it ran.

## 0.19.0

### Fixed

- **A busy agent never updated itself.** `restart_if_self_updated`
  waited for the work queue to drain before restarting, and on an
  agent that keeps being asked things the queue never drains — every
  check logged "holding the restart" while more work arrived. 0.17.0
  and 0.18.0 were both committed, pushed, and still not running hours
  later for exactly this reason.
- It now restarts between tasks regardless of what is queued.
  `spool_pending_work` already writes the in-flight task and the whole
  queue to disk on shutdown, and the next process replays them, so a
  mid-queue restart costs a short delay rather than a lost message —
  which is what the drain guard was written to prevent before the
  spool existed.

## 0.18.0

### Added

- **Every log line now says which request it belongs to.** Tailing
  `log/dispatch.log` showed a wall of `→ tool_use` lines with no way to
  tell what was being worked on — the "Handling room message" header
  scrolls away in seconds and never comes back. Lines now carry a task
  tag: `[#Claude is there a limit on the web working log] → tool_use
  Bash(...)`, and `[idle]` when nothing is in flight.
- The tag is a `contextvars` value set when a task starts and cleared in
  the worker's `finally`, so it survives `asyncio.to_thread` — which is
  where the tool_use lines are actually logged from. A tag that did not
  propagate across that boundary would leave exactly the lines you want
  labelled as the only unlabelled ones, so there is a test for it.

## 0.17.0

### Fixed

- **The room stopped showing the working log after 120 lines.** `emit`
  returned early once `sent` hit `ROOM_PROGRESS_MAX`, so a longer run
  went silent in the web and mobile trail while the terminal log kept
  scrolling — indistinguishable from a wedged run. The live ceiling is
  now 1000, and hitting it posts one line saying the trail was
  truncated instead of just stopping. Everything downstream already
  trims oldest-first (300 in Redis, 300 in both clients), so the newest
  activity is what survives.
- The saved run document no longer inherits the live cap: `steps` fills
  to `ROOM_RUN_STEPS_MAX` (500) on its own, where before it stopped at
  120 alongside the emit and made that constant dead.

## 0.16.0

- **Nothing waits on a response for more than 90 seconds.** The
  streamed run had no timeout at all: iterating `proc.stdout` blocks
  with no way out, so a wedged claude — a hung tool call, a dead
  network read — held dispatch open forever behind a typing indicator
  and the asker never heard back. A daemon thread now does the
  blocking read and the run loop waits on a queue it can time out.
- Every window of silence is reported to the room ("still working —
  nothing back for 90s") instead of rendering as nothing.
  `STALL_WINDOWS_BEFORE_KILL` consecutive windows means wedged, not
  thinking: the process group is killed (SIGTERM, then SIGKILL) and
  whatever the run did produce is returned with a note. The claude
  subprocess gets its own session so the kill can't reach dispatch.
- The two blind-wait paths — the non-streamed fallback (was 1800 s)
  and the git helper (was 300 s) — now share one
  `SUBPROCESS_HARD_CAP_SECONDS`, and a test fails if any timeout
  literal in the module climbs back over it.
- **The room prompt teaches the ceiling.** Every Bash call gets
  `timeout: 90000` or less; run the tests that cover the change, never
  the whole suite; background anything genuinely long and poll it
  rather than raising the timeout. Whole-suite runs (`bin/system-test`
  with no argument at 144 s, bare `bash ./test.sh`) were the single
  biggest chunk of a room turn's wall clock.
- Room messages log 1000 characters instead of 80 — reconstructing
  what was actually asked was impossible from an 80-character prefix.
- **The ask buttons are wired end to end.** `room_reply` echoes
  `room_reply.posted` with the hashid it just created, `post_room_reply`
  waits for each chunk's acknowledgement so the ask hangs off the
  message that *ends* the reply, and `room_ask` emits against it. A
  server that never acknowledges costs one timeout and the ask, never
  the reply.

## 0.15.0

- **Claude can ask the room a question instead of guessing.** A reply
  may end with a fenced ` ```ask ` block declaring a prompt, a mode
  (`one` / `many` / `text`) and its options; the room prompt teaches
  the shape with one example, which is what makes it fire at all.
- The fence never reaches the room. `parse_room_ask` strips it and
  `ask_fallback` appends only what the prose left out — the prompt if
  it wasn't restated, a numbered option list if the options weren't
  named. The widget and mobile builds that render no buttons still get
  a question someone can answer by typing "2".
- **The reply always survives the ask.** Unparseable JSON, a non-object,
  a block over 20 KB, a missing prompt, or no options in a mode that
  needs them all leave the raw text exactly as the model wrote it, and
  the whole parse is wrapped so nothing it does can end a run. Options
  normalize to `RoomAsk`'s own caps (12 options, 120-char labels,
  500-char prompt) so what the fallback lists is what the room stores.
- 19 tests for the two functions.
- **Buttons are not wired up yet.** `AdminFeedbackChannel#room_ask`
  needs the hashid of the message the question hangs under, and nothing
  reports the hashid of a reply dispatch just posted: `room_reply`
  returns nothing, `/api/v1` has no rooms endpoint, `RoomChannel`
  rejects a connection with no `current_user`, and the bot's own post
  never re-broadcasts. Emitting `room_ask` is a few lines once
  `room_reply` echoes the posted hashid back.

## 0.14.0

- **The narration between tool calls now reaches the room.** It was
  being dropped twice: `text_delta` returned early in the room
  handler, and whatever had accumulated was then overwritten in the
  reply by the CLI's own `result` text. So "Now the view marker, the
  copy-link action, and the JS" — the most readable line in a run —
  went nowhere, and the trail was tool calls only.
- The rule it turns on: a text block is NARRATION when more work
  follows it and the ANSWER when nothing does, and which it is can't
  be known until the next event arrives. So text is HELD — flushed as
  a trail line when a tool call or a thought comes next, dropped at
  `result`, because by then it is the reply and saying it twice helps
  nobody. Consecutive text with no work between it is one line, not
  two, so a multi-block answer isn't half-echoed into the trail.
- Extracted as `ProgressTrail` rather than left in the closure, so the
  rule is testable: 7 tests covering narration vs answer, consecutive
  blocks, a run ending on a tool call, a one-line answer producing no
  trail at all, and trimming.

## 0.13.0

- **`install.sh`** — installs, updates and removes dispatch instances.
  Creates the venv, installs a systemd TEMPLATE unit
  (`vroxy-dispatch@<workspace>.service`) so a second workspace costs
  one env file rather than a second copy of the unit, asks for the
  host and a workspace token, and **confirms the workspace by name**
  via `GET /api/v1/whoami` before wiring anything to it. `--update`
  pulls, reinstalls deps and restarts every instance from OUTSIDE
  their cgroups; `--list` and `--remove` do the obvious.
- The token is read with `read -s` and written to a 0640 file owned by
  root — never to stdout, the shell history, or the process list.
- **`VROXY_INSTALL_ID` / `VROXY_AGENT_NAME` ride on the heartbeat.**
  The server (vroxy_web 2.82.0) resolves the agent row by the install
  id and registers a new one the first time it sees it, which is what
  lets several dispatch processes serve one workspace — each with its
  own room and its own `@Name`. Only sent when configured: an install
  predating `install.sh` keeps the old single-agent resolution instead
  of registering a duplicate under a name nobody chose.
- The install id is generated once and never regenerated. Rewriting it
  would orphan the agent row, its room and its history.

## 0.12.0

- **Says where a request is before it produces anything.** New
  `room_status` action (vroxy_web 2.80.0): `queued` the moment a room
  message lands on the work queue, `working` when the worker picks it
  up. One in-flight run at a time means a request can sit for twenty
  minutes before the first tool call, and until now that looked
  exactly like a message nobody received.
- Best-effort, like every other status frame — a run is never worth
  losing over a badge.

## 0.11.0

- **A stop no longer swallows the queue.** The work queue lives in
  memory and the server broadcasts each `room.message` exactly once,
  so anything queued when systemd killed the cgroup was gone with no
  trace — the asker simply never heard back. Seen for real on
  2026-09-06: a restart armed at 19:16:37 while a request was still
  queued, and the request evaporated. SIGTERM/SIGINT now spool the
  in-flight task and everything behind it to
  `~/.cache/vroxy-dispatch/work-spool.json`, and the next process
  re-queues them before it even opens the socket, in the order they
  were asked.
- The IN-FLIGHT task is spooled first, deliberately: it was taken off
  the queue but never answered, so from the asker's side it is exactly
  as lost as the ones behind it, and it was asked first. Bounded to 50
  items and 30 minutes — replaying a half-hour-old question is worse
  than dropping it, since the answer arrives with no context.
- **A refused handshake is an ordinary event, not a crash.** Railway
  answers `502` for a few seconds mid-deploy;
  `websockets.InvalidStatusCode` isn't `ConnectionClosed`, so it fell
  through to the catch-all and was logged as "Unexpected error in
  cable loop" with a full traceback, then retried on a flat 5s instead
  of the backoff. Now caught as `websockets.WebSocketException`, which
  covers a rejected handshake as well as a dropped socket.
- **Room answers are threaded under the message that asked** — the
  final reply passed no `reply_to`, so answers floated free of their
  questions in a busy room. The timeout, crash and empty-response
  replies thread too.
- The test suite no longer writes into `log/dispatch.log`. It
  exercises the real reply and self-restart paths, so every run was
  filing fake "Room reply sent" lines into the operator's log and
  making the real history unreadable.

## 0.10.0

- **Dispatch restarts itself when a run edits its own checkout.**
  "@Dispatch ship a fix to yourself" left the process running the OLD
  code while the heartbeat reported the new version number. After every
  finished task it hashes the files systemd actually executes
  (`feedback_agent.py` + `bin/claude-chat`) against what it booted with
  — hashing bytes rather than reading `AGENT_VERSION` catches a fix
  shipped without a version bump, and an edit never committed.
- Four guards before it goes. It **waits for the work queue to drain**
  (that queue is in memory; restarting on top of it swallows the
  messages still on it), **byte-compiles what's on disk** (a restart
  into a SyntaxError is a crash loop — systemd hits the start limit and
  dispatch is off the air until a human notices; it says so in the room
  and stays on the old build instead), says one line that it's going so
  the gap doesn't read as having died, and writes a restart notice to
  `~/.cache/vroxy-dispatch/` because in-memory state can't survive the
  restart it describes.
- The restart is scheduled from OUTSIDE its own cgroup, with
  `systemd-run --on-active=5s --collect systemctl restart <unit>`.
  `systemctl restart` from inside would work, but systemd stops a unit
  by killing its whole cgroup — including any Claude still finishing.
  Falls back to exiting non-zero, and only when the unit's `Restart=`
  policy actually restarts on failure; under `Restart=no` that would
  take dispatch dark, so it reports the failure and keeps serving.
- The new process announces at boot, on `confirm_subscription` — the
  first moment the cable will accept a post: `✅ Back up on
  vroxy_dispatch 0.10.0 (abc1234) — was 0.9.0`, threaded under the
  message that asked. The notice is deleted on READ, before the post is
  attempted: every reconnect confirms the subscription again, and one
  that survived a read would be re-announced on each of them. Notices
  older than 15 minutes are dropped. A task with no room behind it
  restarts without announcing rather than guessing at one.
- 25 new tests, including that the queue-drain and compile guards
  actually bite.

## 0.9.0

- **Every run reports what it cost.** The CLI's `result` event carries
  `total_cost_usd`, `usage` and `num_turns`; all of it was being logged
  and thrown away. A new `room_run` action sends it to Rails at the end
  of a run (vroxy_web 2.78.0) along with the working log, which becomes
  a durable `DispatchRun` row — so spend can be shown per workspace and
  per person.
- The cost figure is reported, never derived. A real session on this box
  used 37.7M cache-read tokens against 19k output, and cache reads price
  at a fraction of fresh input, so multiplying tokens by a rate table
  would have been wrong by an order of magnitude.
- Sent AFTER the answer is posted, and best-effort: a failure to record
  a run must never look like a failure to reply. A timeout, a crash and
  an empty response each record too, marked as errors — a run that cost
  money and produced nothing is exactly the one worth seeing.

## 0.8.0

- **Reasoning reaches the room, not just tool calls.** `thinking`
  blocks were parsed and written to the log and nowhere else; they now
  go out as `room_progress` lines with `kind: thinking` alongside the
  tool lines. The final answer is deliberately not echoed into the
  trail — it arrives as the reply a second later, and saying it twice
  helps nobody.
- Rails keeps these for three days in Redis now (vroxy_web 2.76.0), so
  the cap went to 120 lines per run: a trail worth reopening tomorrow
  can afford to be longer than one that vanishes on refresh.

## 0.7.0

- **A room run reports what it's doing while it does it.** Each tool
  call sends a `room_progress` action (vroxy_web 2.75.0) carrying one
  glanceable line — the tool plus the argument that says what it
  touched, `Read(config/application.rb)`, never the whole input dict —
  tagged with the message that asked so the room UI can hang it under
  that message. Nothing is stored on either side.
- Capped at 60 lines per run and one line per tool call: the point is
  a glance, not a transcript. The send is best-effort and hops from
  the Claude thread to the event loop the same way the widget's
  progress chips already do — a progress line is never worth losing
  the answer over.

## 0.6.0

- **A screenshot posted in a room reaches the agent.** The envelope
  now carries each attachment's fetch URL (vroxy_web 2.72.0), so the
  files are downloaded before the prompt is built and listed in it by
  absolute path — Claude can only look at a picture that exists on
  disk. They land beside the session cache in
  `~/.cache/vroxy-attachments/<message>/`, never in the checkout,
  which would otherwise show up as untracked junk in the very diff
  the run is about to propose.
- Best-effort per file, and bounded: 5 files, 25 MB each, a 20-second
  fetch. A download that fails is logged and skipped — a screenshot
  we couldn't reach must not cost the room its answer. Filenames come
  from whoever uploaded them, so they're reduced to a safe basename
  before anything is written.

## 0.5.0

- **A deploy no longer throws away the run it interrupted.** The work
  queue and its worker were created inside `process_stream` and
  cancelled in its `finally`, so any reconnect destroyed the run in
  flight — the Claude thread kept going, finished, spent its tokens,
  and had nothing left to reply through. Seen for real: a 56-tool-call
  run completed with 3,275 characters of answer at 13:24:06 and no
  reply was ever sent. The queue and worker now live for the process.
- **Handlers hold a `CableLink`, not a socket.** It swaps the
  underlying connection on reconnect and buffers anything sent while
  there isn't one, so a result produced during a deploy is delivered
  when the server comes back rather than written into a dead socket.
  The outbox is bounded and drops oldest-first — a fresh reply
  outranks a stale progress chip.
- Heartbeats and subscribes are explicitly *not* buffered: replaying a
  heartbeat after a reconnect reports a stale status as current, and a
  subscribe belongs to the socket that asked for it.
- The worker is restarted if it ever stops, since a dead worker left
  dispatch connected and permanently deaf.

## 0.4.0

- **Security: a proposal could write outside the project.** The apply
  step did `project_dir / path` with a path the model wrote, and that
  is not a containment check — an absolute path REPLACES the base
  (`Path("/a/b") / "/etc/x"` is `/etc/x`) and `../` walks out of it.
  A proposal naming `~/.ssh/authorized_keys` or
  `~/.claude/settings.json` would have been written there, as this
  user, by the Apply button. Paths are now resolved and confined to
  the project.
- **`.git/` is refused too**, even though it is inside the project: a
  proposal writing `.git/hooks/pre-commit` executes on the very commit
  the apply step is about to make.
- Every path is resolved BEFORE any file is written, so a proposal
  with one bad entry is refused whole rather than half-applied.
- `git add --` so a path can never be parsed as a git flag.

## 0.3.1

- **Refuse a stale proposal instead of reverting work with it.** A
  proposal carries the COMPLETE contents of each file as of the commit
  it was generated against, so applying one after the branch has moved
  silently undoes everything that landed in between. Proposals now
  record `base_sha`, and `handle_approve` compares it to HEAD before
  writing anything — a mismatch explains the drift and asks for the
  request to be filed again rather than quietly rewinding the repo.

## 0.3.0

- **The proposal phase runs in a throwaway git worktree.** Claude
  investigates and edits freely in a detached checkout of HEAD, so
  nothing reaches the real working tree before you approve —
  "pending review" is now literally true. Previously an
  investigation could (and did) leave edits on disk under a card
  that claimed nothing had happened yet.
- The worktree is created as a SIBLING of the project inside
  `CODE_ROOT`, never in `/tmp`: that's what keeps the parent
  workspace's `CLAUDE.md` loading and sibling repos resolving at
  `../vroxy_dispatch`, so a dispatch run has the same context a
  human working in that folder does.
- Because the worktree starts clean, `git diff --numstat` gives an
  exact diffstat, which now rides along with the proposal as
  `stats` and is what the server's ship policy sizes on.
- A run that edits files but emits no fenced proposal has one built
  from the worktree diff rather than losing the work.
- **Dispatch no longer decides how a change ships.** The server
  resolves the workspace/project ship policy and sends the decision
  in `approve.requested`; `handle_approve` obeys it. The system
  prompt now tells the model how the workspace ships instead of
  asking it to infer "PR or not" from the wording of the note.
- **`_git_open_pr` rewritten** — it never returned to the base
  branch, so the next inline ship silently committed onto the
  previous PR's branch. It now branches from `origin/<base_ref>`
  after a fetch, passes `--base`, adds a random suffix so the same
  summary twice can't collide, honors `pr_draft`, links the PR body
  back to the feedback, and returns to the base branch in a
  `finally` — including when `gh pr create` fails.
- `_git_inline_ship` commits to the configured base branch rather
  than whatever happened to be checked out, and both paths refuse
  to switch branches over uncommitted work rather than discarding
  an operator's changes.
- A PR is reported back to the chat as a structured
  `kind: "pull_request"` reply so it renders as a link card.

## 0.2.1

- **Logs to a file as well as the terminal.** `log/dispatch.log`,
  rotating at 10 MB × 5 backups, so a run started in a shell stays
  readable (`tail -f`) after that shell is gone — and so a turn that
  misbehaved can be read back rather than reconstructed. `LOG_FILE`
  overrides the path, `LOG_FILE=""` disables it, and an unwritable
  path warns instead of taking dispatch down.

## 0.2.0

- **Rooms.** Dispatch now reads and answers in workspace chat rooms,
  not just the feedback queue. Handles `room.message`, replies with
  the new `room_reply` action (posted as the `dispatch@vroxy.ai` bot
  through `RoomMessageService`), and keeps a live typing indicator
  via `room_typing` for the length of a run. Per-room opt-in on the
  Rails side (`Room#dispatch_mode`: `off` / `mentioned` / `all`); the
  bot's own posts and unaddressed webhook pings never trigger a run.
- Room answers are conversation, not the feedback pipeline: a chat-
  shaped system prompt, no proposal block, no tool chips in the room
  log, and each room gets its own Claude session.
- Long answers split across messages at `RoomMessage::BODY_MAX` on
  paragraph boundaries rather than being truncated.
- **`--reset`** clears stored Claude sessions and exits: all of this
  project's by default, or named rooms by hashid. `--sessions` lists
  what's stored. The same thing is reachable in-room as `/reset`
  (aliases `/clear`, `/new`), which answers without a Claude run.
  `bin/claude-chat /clear` only ever cleared the non-streamed
  session, which is why it never fixed the streamed path.

## 0.1.1

- Recover from a stale `--resume` session id instead of reporting
  "(Claude returned an empty response.)" forever. A stored id can
  outlive its transcript (cleared history, different host, wiped
  `~/.claude`); `claude --resume` then exits 1 having produced
  nothing. Both the streamed path and `bin/claude-chat` now drop the
  id and retry fresh once on that signature.
- Stop persisting the session id when the run failed — the streamed
  path wrote the dead id back after every failure, so the state was
  self-perpetuating.
- A streamed run that exits non-zero with no text and no tool calls
  now raises (with stderr attached) rather than returning `""`, so
  the non-streamed fallback actually engages and the operator sees
  the real error.

## 0.1.0

- Initial port from `vroxy_dispatch/feedback_agent.py`.
- Adapted to ctovibe_web's tenant-scoped `AdminFeedbackChannel`:
  service auth via `Tenant`-owned `ApiToken` (`platform:dispatch` or
  `full` scope); one dispatch process = one tenant; hashid chat/
  message ids on the wire; heartbeat cached under
  `ctovibe_dispatch:heartbeat:<tenant.id>` with a 60 s TTL.
- Handles `feedback.created`, `feedback.followup`, `approve.requested`.
- Streamed Claude output forwarded as live tool chips via `progress`;
  falls back to `claude-chat` (non-streamed) if the stream flag
  breaks.
- Inline-ship path bumps `version_bump.sh` when present (matches
  ctovibe_web layout); PR path branches + `gh pr create`s.
- `bin/claude-chat` copied verbatim from vroxy_dispatch (project-
  agnostic).
- 8 unit tests (prompt build + proposal parse).
