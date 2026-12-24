# Development

Arena uses upstream's toolchain and workflow; [DEVELOPER_SETUP.md](../../DEVELOPER_SETUP.md) and
`AGENTS.md` are the reference. This page adds what is specific to the fork.

## Setup

```bash
scripts/dev-setup.sh          # pinned Python, uv, Node, dependencies and Trunk
scripts/dev-setup.sh --db     # also MariaDB and the test database (Debian/Ubuntu)
```

On a system without `apt` (Fedora, Bazzite and other immutable systems), the backend's MariaDB
driver can't find its headers and `--db` can't install the server. Run the script in a Debian
distrobox instead; it shares the home folder, so the checkout and the tools are the same:

```bash
distrobox create --name romm-dev --image docker.io/library/debian:13
distrobox enter romm-dev -- bash -lc 'sudo apt-get install -y curl ca-certificates xz-utils git build-essential pkg-config libmagic1 && scripts/dev-setup.sh --db'
distrobox enter romm-dev -- bash -lc 'sudo service mariadb start; cd backend && uv run pytest -n auto tests/endpoints/test_arena_*.py'
```

MariaDB doesn't start by itself when the distrobox starts; the last line starts it.

Remotes: `origin` is `rhellxt/romm-arena`, `upstream` is `rommapp/romm`.

## Tests

Never run the whole backend suite locally (see `AGENTS.md`). For Arena:

```bash
cd backend
uv run pytest -n auto tests/endpoints/test_arena_*.py
uv run pytest tests/handler/auth/test_password_reset_link.py   # after touching the reset email
uv run pytest -n auto tests/endpoints/test_netplay.py tests/endpoints/sockets/   # after touching Netplay
```

| File                         | Covers                                                                                                       |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `test_arena_lobby_access.py` | The Lobby is public by default; when closed it refuses visitors and the kiosk guest; only an admin closes it |
| `test_arena_netplay.py`      | The rooms list hides rooms for hidden or unknown ROMs and refuses anonymous callers                          |
| `test_arena_status.py`       | Lobby players get their avatar from upstream's avatar endpoint, or none without an avatar                    |

New Arena endpoints get tests in `backend/tests/endpoints/test_arena_*.py`.

Frontend:

```bash
cd frontend
npm run typecheck
npm run test
npm run build
```

Lint and format both stacks with `trunk fmt && trunk check`.

## Translations

- Arena's interface strings: `frontend/src/arena/locales/<locale>.json`, one file per upstream
  locale in `frontend/src/locales/`, used as `t("arena.<key>")`. `en_US` is the source; `en_GB`
  reuses it, and a locale without a file falls back to English. Add every key to all the files in
  the same change. `src/arena/locales/index.test.ts` checks that each file has the `en_US` keys,
  the same `{placeholders}` and the same number of plural forms, and that every upstream locale has
  a file. Strings are merged with `mergeArenaLocale` only after upstream's `loadLocale` has
  loaded the language, since that call replaces the language's whole bundle. Product names (RomP, Netplay, EmulatorJS, WebStation, RetroAchievements) stay untranslated.
- Plurals use two forms (`one | other`). Where a language needs more, phrase the other form so it
  reads right for any number, as upstream does (`Игроков: {n}`).
- The password reset email: `backend/arena/i18n.py` (Portuguese when `Accept-Language` starts with
  `pt`).
- Upstream's strings stay in `frontend/src/locales/` and follow the `frontend-i18n` skill.

## Logo

The source is `.github/resources/romm-arena-logo.webp` (2048 px, transparent). Every logo file
RomM ships is generated from it with ImageMagick, under its upstream name:

- The circle (crop `1240x1240+404+270`): `frontend/assets/isotipo.png` and `.svg`, the used
  `frontend/assets/logos/romm_logo_xbox_one_circle*` files (the splash one in grayscale), the
  favicons and app icons in `frontend/public/`, and `.github/resources/isotipo.*`.
- The wordmark "RomM Arena / Netplay" (crop `1259x285+397+1578`), which replaces RomM's name:
  `frontend/assets/logotipo.*` and `.github/resources/logotipo.*`.

The `.svg` files wrap a WebP (`<image href="data:image/webp;base64,...">`), so the paths the upstream
code uses stay valid. An instance can still upload its own logo in `/settings/arena`.

## Version

`ARENA_VERSION` is in three places, which change together:

- `backend/arena/__init__.py`
- `frontend/src/arena/index.ts`
- the default `arena_version` in `frontend/src/arena/store.ts`

`GET /api/arena/health` returns it with the upstream version. Raising it follows the
[release notes](release-notes.md) rule in [GEMINI.md](../../GEMINI.md#release-notes-automatic).

## CI

Most workflows come from upstream and listen to `master`:

| Event          | What runs                                                                                                       |
| -------------- | --------------------------------------------------------------------------------------------------------------- |
| Push to `main` | `docker-arena.yml` only (builds and publishes the image)                                                        |
| `v*` tag       | `docker-arena.yml` (versioned image)                                                                            |
| Pull request   | Upstream's checks: `pytest.yml`, `frontend.yml`, `trunk-check.yml`, `mypy.yml`, `migrations.yml` and the others |

So a push straight to `main` publishes an image without running tests: run them locally first, and
use a PR for risky changes.

## Bringing in upstream

```bash
git fetch upstream --tags
git switch -c merge-upstream-<version> main
git merge <tag or upstream/master>
```

Resolve conflicts with the [hooks list](architecture.md#hooks-in-upstream-files) at hand, run the
Arena tests and those of every file that had a conflict, then open a PR to `main`. Update the
upstream version badge and the fork notice in `README.md`.
