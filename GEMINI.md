# RomM Arena: project guide for AI models

The main instruction file for this fork. It holds only the essentials; details live in
`docs/arena/*.md` and should be read **only when the task calls for them** (see the
[index](#documentation-index)).

## What it is

A fork of [RomM](https://github.com/rommapp/romm) (self-hosted ROM manager and player, FastAPI +
Vue) that adds a community layer: a live Lobby with rankings, white-label branding and themes, a
player Guide, and **browser Netplay over WebRTC streaming** that plays together with the desktop app
[RomP Netplay](https://github.com/rhellxt/RomP-Netplay). In Netplay the Host runs the game and streams
H.264 video and Opus audio; the Guests only watch and send their controls.

- Repository: `rhellxt/romm-arena`, main branch **`main`**. Upstream: `rommapp/romm` (branch `master`,
  base tag `5.5.2`), as the `upstream` remote.
- Sibling project: `rhellxt/RomP-Netplay`, which shares the Netplay protocol (see
  [Invariants](#invariants)).
- Version: `ARENA_VERSION` (currently `0.4.2`), see [docs/arena/development.md](docs/arena/development.md#version).
- Status: active prototype. License: AGPL-3.0-only, like upstream.

## Upstream rules

`AGENTS.md`, `backend/AGENTS.md`, `frontend/AGENTS.md` and the skills in `.claude/skills/` come from
upstream and **still apply to all code here**, including Arena code: layering, visibility as access
control, scoped test runs (never the whole backend suite), Trunk, no em-dashes, short comments,
English only. Read them when the task touches that area. Don't edit them: they change with every
upstream merge. Where they disagree with this file, this file wins in this fork; the differences are:

| Upstream rule                                | In this fork                                                                             |
| -------------------------------------------- | ---------------------------------------------------------------------------------------- |
| Branch off `master`, PRs against `master`    | Work on `main`; see [Branches and pull requests](#branches-and-pull-requests-automatic)  |
| Disclose AI use in the PR (`AI_POLICY.md`)   | Applies to PRs sent to `rommapp/romm`. In this fork, no AI credit in commits (see below) |
| Link PRs to issues, PR template, screenshots | Only for PRs sent to `rommapp/romm`, or when this fork uses a PR                         |

## Commands

| Goal                                                           | Command                                                                                   |
| -------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| Install the whole environment (pinned Python, uv, Node, Trunk) | `scripts/dev-setup.sh` (`--db` adds MariaDB, Debian/Ubuntu)                               |
| Arena backend tests                                            | `cd backend && uv run pytest -n auto tests/endpoints/test_arena_*.py`                     |
| Other backend tests                                            | the test file mirroring each changed module, as `AGENTS.md` describes                     |
| Backend types                                                  | `cd backend && uv run mypy --config-file ../.trunk/configs/mypy.ini .`                    |
| Frontend checks                                                | `cd frontend && npm run typecheck && npm run test`                                        |
| i18n parity (upstream locales)                                 | `cd frontend && python3 src/locales/check_i18n_locales.py`                                |
| Lint and format                                                | `trunk fmt && trunk check`                                                                |
| Run locally                                                    | `DEVELOPER_SETUP.md`, or Docker with [docs/arena/deployment.md](docs/arena/deployment.md) |

On a push to `main`, CI only builds the Docker image; tests and lint run on pull requests only
([details](docs/arena/development.md#ci)). Run the checks above yourself before pushing.

## Code map

| Path                                                               | Role                                                                                       |
| ------------------------------------------------------------------ | ------------------------------------------------------------------------------------------ |
| `backend/arena/`                                                   | Every Arena endpoint (`/api/arena/*`), table, service and helper                           |
| `frontend/src/arena/`                                              | Every Arena view, component, store, theme and locale                                       |
| `backend/tests/endpoints/test_arena_*.py`                          | Arena endpoint tests                                                                       |
| `examples/docker-compose*.yml`, `examples/turnserver.conf.example` | Deployment with TURN                                                                       |
| `.github/workflows/docker-arena.yml`                               | Builds and publishes `ghcr.io/rhellxt/romm-arena`                                          |
| Small hooks in upstream files                                      | Listed in [docs/arena/architecture.md](docs/arena/architecture.md#hooks-in-upstream-files) |

Netplay entry points: `frontend/src/arena/components/NetplayGuestPlayer.vue` (browser Guest),
`NetplayLobbyModal.vue` and `netplayLobbyStore.ts` (lobby), `backend/arena/status_service.py`
(`list_open_netplay_rooms`), `backend/arena/netplay_auth.py` (Client Token on the socket),
`backend/endpoints/sockets/netplay.py` (upstream signaling, with Arena's hook).

## Invariants

1. **Arena stays isolated.** New code goes under `backend/arena/` and `frontend/src/arena/`. An
   upstream file gets at most a small hook (an import, a router include, a component mount); every
   hook is listed in [architecture.md](docs/arena/architecture.md#hooks-in-upstream-files). This
   keeps upstream merges easy.
2. **Arena tables live outside Alembic.** They are in `arena_metadata` (`backend/arena/db.py`) and
   are created by `ensure_arena_tables()` at startup. Never add an Alembic revision for them, and
   never add an Arena column to an upstream model. `create_all` doesn't alter existing tables: a
   new column needs its own `ALTER` step, written to be run again safely.
3. **The Netplay messages are those of RomM 5.5.x, EmulatorJS and RomP Netplay.** Changing the
   Socket.IO events, the `inputs` DataChannel, the voice track or chat breaks play with RomP. Read
   [docs/arena/netplay.md](docs/arena/netplay.md) first, and make the same change in RomP Netplay
   (`crates/romp-netplay` and the web player in `scripts/patch_romm_netplay_token.py`).
4. **Visibility is access control here too.** Anything Arena lists that is linked to a ROM or
   platform is filtered by what the caller can see (the Netplay rooms use `perms.can_see_rom`). The
   kiosk guest (`is_kiosk_guest`, user id `-1`) is an anonymous visitor, never a signed-in player.
5. **One version, three places.** `ARENA_VERSION` in `backend/arena/__init__.py` and
   `frontend/src/arena/index.ts`, and the default in `frontend/src/arena/store.ts`, always change
   together.
6. **Arena text covers every upstream language.** `frontend/src/arena/locales/` has one JSON per
   upstream locale (`en_GB` reuses `en_US`); a new interface string goes in all of them in the same
   change, and `src/arena/locales/index.test.ts` fails on a missing key or placeholder. Emails are
   in `backend/arena/i18n.py` (English and Portuguese). Upstream locale files are not edited for
   Arena strings.
7. **Private notes stay private.** `context.md` (ignored by git) holds local network details.
   Never copy addresses, hostnames, tokens or passwords from it, or from anywhere, into commits,
   docs or logs.

## Working rules

### Fixes the developer reports: test before committing

When the developer reports a problem they found while testing, apply the fix to the running test
instance first and ask them to test it there. Commit and push only after they confirm it works;
until then nothing goes to git.

- Backend: copy the changed files into `/backend` in the test container, then restart it.
- Frontend: run `npm run build` locally and copy the contents of `frontend/dist/` into
  `/var/www/html` in the container.
- The hot patch is lost when the container is recreated; the image CI builds after the commit
  replaces it.

The developer's private notes say where the test instance runs; never write its address here.

### Commits, push and documentation (automatic)

Once a change is ready (for a reported fix, once the developer has confirmed it), without asking:

1. Run checks in proportion to the change ([Commands](#commands)).
2. In the same batch, update the documentation it affects: `docs/arena/*.md`, this file,
   `README.md`. Every change also goes in the [release notes](#release-notes-automatic).
3. Make **small commits**, one subject each. Titles follow the conventional style the history uses:
   `feat(arena): ...`, `fix(arena): ...`, `docs(arena): ...`, imperative, saying what changes. Add
   files by name; don't use `git add -A`.
4. Run `git pull --rebase` and `git push`.
5. Check the commit's CI (`gh run list`, if `gh` is installed) and fix what the change broke.

Don't add a co-author or any other credit for an AI tool or model to commits. A PR sent to
`rommapp/romm` still discloses AI use, as `AI_POLICY.md` requires.

### After fixing a problem (automatic)

A fix isn't finished until the documentation matches it. In the same batch as the fix:

1. In [Known problems](docs/arena/troubleshooting.md#known-problems), remove the entry if nobody is
   affected any more, or say which version fixes it. Update the "Checked on" date.
2. Correct the symptom tables in `docs/arena/troubleshooting.md` if the cause or the remedy changed.
3. Update the `docs/arena/*.md` page that describes the behavior. Change this file only if a rule,
   command, path or invariant changed; if the problem could come back, add an invariant.

A problem found but not fixed goes in Known problems too, with its cause and a workaround. Only call
something fixed after checking it; until then, write what is still missing.

### Release notes (automatic)

`docs/arena/release-notes.md` is the project's timeline: every change, internal ones included.

1. **With each change**, add a line under _Unreleased_: the area in bold, then what changed in plain
   words. Related commits share one line.
2. **Each batch pushed to `main` is a release**, without asking. `ARENA_VERSION` goes up by one
   patch number per change commit in the batch (two commits: `0.4.0` to `0.4.2`); a minor or major
   bump only when the developer asks. Then turn _Unreleased_ into a section for that version with
   the date and a one-line summary, add the commit links, add its row to the table and leave a new,
   empty _Unreleased_. The last commit is `chore(arena): release <version>`.
3. **Tag it:** push `v<version>` with the batch, so CI publishes the fixed image and `latest` for
   people updating their containers, and set its status in the table.

### Bringing in upstream

Merge `upstream/master` (or a release tag) into a branch, never rebase `main`. Then set
`ROMM_BASE_VERSION` in `frontend/src/arena/about.ts` (the About dialog's "Based on" tile and its
link) and the base tag at the top of this file to the merged release. Resolve conflicts
keeping both sides' intent; the hooks list in
[architecture.md](docs/arena/architecture.md#hooks-in-upstream-files) says what Arena changed in each
upstream file. Afterwards, run the Arena tests and the tests of every upstream file with a conflict,
and check the Netplay socket still accepts a Client Token ([netplay.md](docs/arena/netplay.md)).

### Branches and pull requests (automatic)

- Small changes go straight to `main`. Use a branch and a PR for long or risky work, upstream
  merges, or when asked to. A PR also runs the test and lint workflows that a push to `main` doesn't.
- The model opens the PR, reviews its own diff, follows CI, fixes failures and merges it with a squash
  once CI is green, without consulting the developer.
- GitHub doesn't let authors approve their own PRs. If branch protection requires someone else's
  approval, say so; don't work around the protection.

### Conflicts

Resolve them yourself, keeping the intent of both sides, and run the tests afterwards. For
`uv.lock` and `package-lock.json`, generate the file again instead of editing the conflict markers.

### When to ask

Ask the developer, through a prompt with options and a recommendation, only when there is a real
decision to make: product behavior, a compatibility break with RomP or upstream, data loss, a conflict
whose two sides can't coexist, or publishing a release nobody asked for. A technical detail with a
conventional solution is no reason to ask.

### Limits

- Never `push --force` to `main`, never move published tags, never discard someone else's work
  (uncommitted changes and stashes included).
- Never put tokens (`rmm_...`), passwords, keys or private addresses in commits or logs.

### Robustness

- An Arena failure must not take down RomM: a failed Arena call answers with an error, and a failed
  background task (rankings collector, streaming probe) logs and goes on.
- Anything that can fail (network, Valkey, database, an external node) needs a fallback or a handled
  error. Models to follow: `streaming_health.py` (short timeouts, cached result, offline node hidden)
  and the collector lock in `rankings_service.py`.
- Put a timeout on every network wait, in the backend and in the browser.
- One Guest failing doesn't take down the room; Netplay failing doesn't take down the page.
- A fallback doesn't hide the error: log it and, if the user would notice the effect, show it.

### Logs

- Backend: `from logger.logger import log`, never `print`. `log.error`: what was asked for didn't
  happen. `log.warning`: a fallback or degradation. `log.info`: a change of state. `log.debug`:
  repetitive work.
- Frontend: no `console.log` left in committed code; a handled error that the user would notice goes
  to the interface.

## Language

Everything in the repository is in **English**: documentation, code, comments, log messages and
commit messages; the only exceptions are the `pt_BR` locale and the Portuguese email in
`backend/arena/i18n.py`. Talk to the developer in the chat in Brazilian Portuguese.

## Keeping this documentation

- This file **must not exceed 40,000 characters** (`wc -m GEMINI.md`). When it grows, move detail to
  `docs/arena/` and leave one line and the link here.
- Every new document in `docs/arena/` goes in the index below.
- Document what the code does, checked against the code, not what is intended.
- `CLAUDE.md` only points here; rules go in this file or in `docs/arena/*.md`.

## Documentation index

| Document                                                                     | Read it to                                                                          |
| ---------------------------------------------------------------------------- | ----------------------------------------------------------------------------------- |
| [docs/arena/architecture.md](docs/arena/architecture.md)                     | understand Arena's modules, endpoints, tables, presence and hooks in upstream files |
| [docs/arena/netplay.md](docs/arena/netplay.md)                               | work on the lobby, the browser Guest, signaling, voice, chat or RomP compatibility  |
| [docs/arena/deployment.md](docs/arena/deployment.md)                         | run the Docker image, set up TURN, a reverse proxy or settings                      |
| [docs/arena/development.md](docs/arena/development.md)                       | set up, test, translate, version, understand CI                                     |
| [docs/arena/troubleshooting.md](docs/arena/troubleshooting.md)               | diagnose a problem; known problems                                                  |
| [docs/arena/release-notes.md](docs/arena/release-notes.md)                   | see or record what changed                                                          |
| `AGENTS.md`, `docs/BACKEND_ARCHITECTURE.md`, `docs/FRONTEND_ARCHITECTURE.md` | upstream's rules and architecture                                                   |
