# Architecture

Arena is a layer on top of upstream RomM. Upstream's own architecture is in
[BACKEND_ARCHITECTURE.md](../BACKEND_ARCHITECTURE.md) and
[FRONTEND_ARCHITECTURE.md](../FRONTEND_ARCHITECTURE.md); this page covers only what Arena adds.

## Overview

```mermaid
flowchart LR
  subgraph Browser
    UI["frontend/src/arena<br/>Lobby, Guide, Settings, Netplay"]
    Tracker["presenceTracker.ts<br/>heartbeat every 25 s"]
  end
  subgraph Backend["RomM backend (FastAPI)"]
    Router["arena/router.py<br/>/api/arena/*"]
    Status["status_service.py"]
    Rank["rankings_service.py<br/>collector every 60 s"]
    Sock["/netplay/socket.io<br/>(upstream, Arena auth hook)"]
  end
  Valkey[("Valkey<br/>arena:presence:*")]
  DB[("Database<br/>arena_settings, arena_play_minutes")]
  RomP["RomP Netplay<br/>(desktop)"]
  UI --> Router
  Tracker --> Router
  Router --> Status
  Router --> Rank
  Status --> Valkey
  Rank --> Valkey
  Rank --> DB
  Router --> DB
  UI <--> Sock
  RomP <--> Sock
```

## Backend modules (`backend/arena/`)

| File                  | Role                                                                                                 |
| --------------------- | ---------------------------------------------------------------------------------------------------- |
| `__init__.py`         | `ARENA_VERSION`                                                                                      |
| `router.py`           | Every `/api/arena/*` endpoint                                                                        |
| `db.py`               | `arena_metadata`, the two tables, `ensure_arena_tables()`                                            |
| `settings_service.py` | Settings stored as key and value, logo upload, `ArenaConfigResponse`                                 |
| `presence.py`         | Per-tab presence in Valkey (`arena:presence:<user>:<tab>`, 65 s TTL)                                 |
| `status_service.py`   | Lobby payload (KPIs, players online, recently added ROMs), open Netplay rooms filtered by visibility |
| `rankings_service.py` | Background collector of play minutes and Daily/Weekly/Monthly rankings                               |
| `netplay_reaper.py`   | Background sweep that removes Netplay players whose socket is gone, such as after a restart          |
| `streaming_health.py` | Probes streaming brokers and hides the ones offline                                                  |
| `netplay_auth.py`     | Client Token (`rmm_...`) authentication on the Netplay socket                                        |
| `i18n.py`             | Password reset email in English or Portuguese, with the instance title                               |
| `link_preview.py`     | Link-preview meta tags (`og:*`) from the instance's title, subtitle and logo, included by nginx      |

## Endpoints

All under `/api/arena`.

| Method and path                | Who                                                                                                        | Returns                                                                                           |
| ------------------------------ | ---------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------- |
| `GET /health`                  | anyone                                                                                                     | Arena and upstream versions                                                                       |
| `GET /config`                  | anyone                                                                                                     | Branding, theme and feature flags                                                                 |
| `PATCH /settings`              | `users.write` (admin)                                                                                      | Updates settings                                                                                  |
| `POST /logo`, `DELETE /logo`   | `users.write` (admin)                                                                                      | Uploads or removes the logo (max 2 MB; PNG, JPEG, WebP, SVG, ICO)                                 |
| `GET /logo`                    | anyone                                                                                                     | The logo file                                                                                     |
| `POST /presence`               | signed-in user, not the kiosk guest                                                                        | 204; records the tab's presence                                                                   |
| `GET /status`, `GET /rankings` | anyone while the Lobby is public; otherwise signed-in users, not the kiosk guest                           | Lobby and rankings; visitors get no recently added ROMs when `public_recent_games_enabled` is off |
| `GET /avatars/{user_id}`       | like `GET /status`; a visitor only gets the avatars of people the Lobby lists right now, a player gets any | Avatars in the Lobby (upstream's `/api/users/{id}/avatar` needs a session)                        |
| `GET /netplay/rooms`           | signed-in user, not the kiosk guest                                                                        | Open rooms for ROMs the user can see; empty without the emulation permission                      |
| `GET /meta`                    | anyone (nginx includes it into `index.html`)                                                               | Link-preview meta tags; empty when the settings can't be read                                     |

Arena also adds `GET /api/netplay/ice-servers` to upstream's Netplay router (`roms.read`).

## Data

**Database.** Two tables in `arena_metadata`, outside upstream's ORM and Alembic:

| Table                | Key                                 | Holds                                                                                                                                              |
| -------------------- | ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `arena_settings`     | `key`                               | One row per setting (`instance_title`, `theme`, `public_status_enabled`, `public_recent_games_enabled`, `recent_games_count`, `guide_*`, `logo_*`) |
| `arena_play_minutes` | `bucket_date`, `username`, `rom_id` | Minutes played per day, user and ROM                                                                                                               |

`ensure_arena_tables()` runs `create_all` at startup. It creates missing tables but never changes
existing ones.

**Valkey.** Presence keys `arena:presence:*` and the collector lock `arena:rankings_collector_lock`
(55 s), so only one backend process counts minutes when several run. The Netplay reaper uses
`arena:netplay:alive:<sid>` (90 s), `arena:netplay:unseen:<sid>` and the lock
`arena:netplay:reaper_lock` (25 s).

**Files.** The logo is saved under `RESOURCES_BASE_PATH/arena/`.

## Presence and rankings

1. Each open tab posts a heartbeat every 25 s with its state: `browsing`, `listening` (the Jukebox is
   playing a soundtrack file) or `playing` (with the ROM). Voice chat audio is not counted as
   listening.
   A tab in a Netplay room as browser Guest reports `playing` with the room's ROM, and sends a
   heartbeat at once on joining or leaving. The server keeps `started_at` while the same ROM goes
   on, so the Lobby shows "Web browser" and the time played; the Netplay badge shows the room.
2. A tab that stops sending disappears after 65 s. A hidden tab that is only browsing stops
   sending; one in a game keeps going. Each page load has its own tab id, and `pagehide` sends an
   offline beacon that clears it.
3. Every 60 s the collector adds one minute to `arena_play_minutes` for each user and ROM being
   played, from upstream's game activity and from presence in `playing` (the browser Netplay Guest).
   A user playing one ROM in both counts once; if presence can't be read, activity still counts.
4. `GET /rankings` adds those minutes up per day, week and month in the server's local timezone (`TZ`) (top 10, plus the caller's position).

## Frontend (`frontend/src/arena/`)

| Path                                                         | Role                                                                                                                                                                                   |
| ------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `index.ts`                                                   | `initArena()`: theme, locales, config, presence tracker                                                                                                                                |
| `store.ts`                                                   | Arena config store (`useArenaStore`)                                                                                                                                                   |
| `presenceTracker.ts`                                         | Heartbeat                                                                                                                                                                              |
| `about.ts`                                                   | Links of the About dialog (`ROMM_BASE_VERSION`: the upstream release merged in), and the Changelog read from `docs/arena/release-notes.md` on GitHub (one entry per level-two heading) |
| `netplayLobbyStore.ts`                                       | Lobby and active Netplay session state                                                                                                                                                 |
| `emulatorjsAudioFix.ts`                                      | Keeps EmulatorJS volume and mute in sync while hosting Netplay                                                                                                                         |
| `views/ArenaStatus.vue`                                      | `/lobby` (alias `/status`). Open Netplay rooms are not listed here: the Netplay button opens them                                                                                      |
| `views/ArenaGuide.vue`                                       | `/guide`                                                                                                                                                                               |
| `views/ArenaSettings.vue`                                    | `/settings/arena`                                                                                                                                                                      |
| `components/NetplayLobbyModal.vue`, `NetplayGuestPlayer.vue` | Netplay lobby and browser Guest ([netplay.md](netplay.md))                                                                                                                             |
| `components/LoginStatusWidget.vue`                           | Live strip on the login screen; its unscoped `:has(.arena-lw)` rule starts the auth column at the top while the strip shows, and AuthLayout centres the card otherwise                 |
| `components/ArenaThemeBg.vue`, `themes/neon.css`             | Neon Glass theme                                                                                                                                                                       |
| `components/NetplayIcon.vue`                                 | The Netplay icon used in the navigation                                                                                                                                                |
| `locales/`                                                   | One JSON per upstream locale (`en_GB` reuses `en_US`), loaded by `import.meta.glob` and merged under the `arena` key of upstream's i18n; `index.test.ts` checks keys and placeholders  |

## Hooks in upstream files

Every upstream file Arena changes, and why. Keep this list exact: it is what an upstream merge has to
preserve.

| File                                                                                                                                                                                                             | Change                                                                                                                                                                               |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `backend/main.py`                                                                                                                                                                                                | Includes `arena_router`; calls `ensure_arena_tables()`; starts and stops the rankings collector and the Netplay reaper                                                               |
| `backend/endpoints/sockets/netplay.py`                                                                                                                                                                           | Falls back to `authenticate_netplay_bearer` on connect; keeps the token's scopes in the session                                                                                      |
| `backend/endpoints/netplay.py`                                                                                                                                                                                   | `GET /api/netplay/ice-servers`                                                                                                                                                       |
| `backend/endpoints/streaming.py`                                                                                                                                                                                 | `filter_online_targets` hides offline streaming nodes                                                                                                                                |
| `backend/config/config_manager.py`                                                                                                                                                                               | `NetplayICEServer.urls` accepts a list                                                                                                                                               |
| `backend/endpoints/auth.py`, `backend/handler/auth/base_handler.py`                                                                                                                                              | Passes `Accept-Language` and uses `arena.i18n` for the reset email                                                                                                                   |
| `frontend/src/main.ts`                                                                                                                                                                                           | Calls `initArena()`                                                                                                                                                                  |
| `frontend/src/RomM.vue`                                                                                                                                                                                          | Mounts the theme background, the Netplay lobby and the Guest player                                                                                                                  |
| `frontend/src/plugins/router.ts`, `plugins/routeNames.ts`, `router/routes.ts`                                                                                                                                    | `/lobby`, `/guide`, `/settings/arena`                                                                                                                                                |
| `frontend/src/components/AppShell/AppNav.vue`, `BottomNav.vue`, `UserMenu.vue`                                                                                                                                   | Arena links and the Netplay button                                                                                                                                                   |
| `frontend/src/components/Settings/SettingsSidebar.vue`                                                                                                                                                           | Arena settings entry                                                                                                                                                                 |
| `frontend/src/components/shared/AuthCard.vue`, `layouts/AuthLayout.vue`, `layouts/AppLayout.vue`                                                                                                                 | Branding and the login status strip (AuthLayout mounts the strip in an `r-auth__column` and keeps upstream's centred `place-items`)                                                  |
| `frontend/src/composables/usePageTitle/index.ts`                                                                                                                                                                 | Instance title in the page title                                                                                                                                                     |
| `frontend/src/components/Dialogs/AboutDialog.vue`, `ChangelogDialog.vue`, `AboutDialog.test.ts`                                                                                                                  | Take their links and releases from `arena/about.ts`: About describes RomM Arena and credits RomM; the Changelog shows Arena's release notes. The test resizes the Arena version tile |
| `frontend/src/components/shared/VersionTag.vue`                                                                                                                                                                  | Shows the Arena version from `arena/about.ts` (`useArenaVersionDisplay`) on the sign-in screens                                                                                      |
| `frontend/src/components/Player/EmulatorJSPlayer.vue`                                                                                                                                                            | Audio fix during Netplay                                                                                                                                                             |
| `AppNav.test.ts`, `BottomNav.test.ts`, `AuthLayout.test.ts`, `usePageTitle/index.test.ts`, `plugins/router.test.ts`, `e2e/support/pages.ts`                                                                      | Mock the route, stub the login status strip, expect the Arena tabs and instance title, merge the Arena messages, list the Arena routes                                               |
| `backend/tests/handler/auth/test_password_reset_link.py`                                                                                                                                                         | Expects the Arena email subject                                                                                                                                                      |
| `backend/endpoints/feeds.py`                                                                                                                                                                                     | The Webrcade feed thumbnail and background are Arena's isotipo and `gallery.png`                                                                                                     |
| `frontend/index.html`                                                                                                                                                                                            | An SSI include of `/_arena/meta` in `<head>`, for the link-preview tags                                                                                                              |
| `docker/nginx/templates/default.conf.template`                                                                                                                                                                   | `location = /index.html` with SSI (and without `gzip_static`), and the internal `/_arena/meta` that calls `GET /api/arena/meta` with 2 s timeouts                                    |
| `frontend/assets/isotipo.*`, `logotipo.*`, `logos/romm_logo_xbox_one_circle*`, `frontend/public/` icons, `.github/resources/isotipo.*`, `logotipo.*`, `.github/resources/screenshots/gallery.png`, `preview.gif` | Replaced by the RomM Arena logo, same names, so upstream code needs no change. On a merge conflict keep Arena's; see [development.md](development.md#logo)                           |
| `README.md`, `.gitignore`, `examples/`, `.github/workflows/docker-arena.yml`                                                                                                                                     | Fork documentation, deployment and image                                                                                                                                             |

To see the current list: `git diff <upstream tag> HEAD --stat -- . ':!backend/arena' ':!frontend/src/arena' ':!docs/arena'`.
