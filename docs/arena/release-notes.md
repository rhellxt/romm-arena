# Release notes: project timeline

What changed in RomM Arena, newest first, since the fork began on 2026-12-20 from upstream RomM. It
covers every change, including work users don't see (tests, CI, documentation). The rules that keep
it up to date are in [GEMINI.md](../../GEMINI.md#release-notes-automatic).

| Version                   | Date             | Status                      |
| ------------------------- | ---------------- | --------------------------- |
| [Unreleased](#unreleased) |                  | In progress                 |
| [0.4.4](#044)             | 2026-12-30       | Image `0.4.4`, tag `v0.4.4` |
| [0.4.3](#043)             | 2026-12-28       | Image `0.4.3`, tag `v0.4.3` |
| [0.4.2](#042)             | 2026-12-24       | Image `0.4.2`, tag `v0.4.2` |
| [0.4.0](#040)             | 2026-12-24       | Image `0.4.0`, tag `v0.4.0` |
| [0.3.0-dev](#030-dev)     | 2026-12-24       | Image `latest` only, no tag |
| [0.2.0-dev](#020-dev)     | 2026-12-23       | Image `latest` only, no tag |
| [0.1.0-dev](#010-dev)     | 2026-12-20 to 21 | Image `latest` only, no tag |

## Unreleased

## 0.4.4

2026-12-30. Sibling versions of the same game no longer appear duplicated in the Lobby's recent games list.

- **Lobby, recently added games:** collapse ROMs that share a `rom_sibling_groups` entry into a
  single card (keeping the newest version) and read in batches until the configured number of unique
  games is filled ([`3220a5e`](https://github.com/rhellxt/romm-arena/commit/3220a5e)).

## 0.4.3

2026-12-28. Daily rankings reset at the server's local midnight instead of UTC midnight.

- **Lobby, rankings:** daily, weekly and monthly rankings now group play minutes by the server's
  local date (following `TZ`) instead of UTC, so the daily reset happens at local midnight rather
  than UTC midnight ([`4938d76`](https://github.com/rhellxt/romm-arena/commit/4938d76)).

## 0.4.2

2026-12-24. A choice of how many recent games the Lobby lists, and a fuller Netplay stats card.

- **Lobby, recently added games:** admins choose how many of the newest games the Lobby lists (7,
  14, 21 or 28) in a box beside the recent games switch in the Arena settings. The default goes from
  8 to 28 ([`cc622e0`](https://github.com/rhellxt/romm-arena/commit/cc622e0)).
- **Netplay stats:** the browser Guest's Stats card has five lines instead of one: resolution and
  fps; ping and bitrate; codecs and packets lost; connection state, protocol and candidate type
  (`relay (TURN)` through coturn); and the Host's encoder ([`3955793`](https://github.com/rhellxt/romm-arena/commit/3955793)).
- **Versioning:** each pushed batch is now a tagged release, one patch number per change commit.

## 0.4.0

2026-12-24. The first release with a fixed tag and image (`ghcr.io/rhellxt/romm-arena:0.4.0`), with link previews that follow the instance's branding.

- **Link previews:** a link to the instance shared in a chat app or social network shows its title,
  subtitle and logo. nginx includes `og:` tags into `index.html` through SSI, from the new
  `GET /api/arena/meta`; a slow or failing backend gives a page without them, never a stuck one ([`045e64f`](https://github.com/rhellxt/romm-arena/commit/045e64f)).
- **Release:** `ARENA_VERSION` is `0.4.0`, the first version without `-dev`, published as the `v0.4.0` tag.

## 0.3.0-dev

2026-12-24. Browser Netplay players counted in the Lobby and rankings, avatars for visitors, Netplay rooms cleared after a restart, and a login that fits on phones.

- **Lobby, online players:** everyone online shares one grid, playing first, then listening and
  browsing, filling a row before the next instead of browsing players always starting a new row ([`43794f7`](https://github.com/rhellxt/romm-arena/commit/43794f7)).
- **Lobby, one card per player:** someone with a tab in a game and another browsing shows only as
  playing (and listening beats browsing), whatever order the tabs report in ([`5fdc3da`](https://github.com/rhellxt/romm-arena/commit/5fdc3da)).
- **Netplay after a restart:** rooms no longer stay stuck when RomM restarts mid-game. A restart
  kills the sockets without their `disconnect`, so their players stayed in the room forever. A new
  Arena reaper removes players whose socket no worker has seen for 90 s, handing the room over or
  deleting it when empty ([`6ea7db1`](https://github.com/rhellxt/romm-arena/commit/6ea7db1)).
- **Lobby, browser Netplay:** a player in a Netplay room from the browser shows as playing on
  "Web browser" with the time played, like the host, instead of a bare "Netplay". Presence keeps
  when the game started, and the rankings collector now credits those minutes too. A game in a
  background tab keeps sending heartbeats, and each page load has its own tab id, so a duplicated
  tab no longer overwrites the playing one ([`43794f7`](https://github.com/rhellxt/romm-arena/commit/43794f7)).
- **Screenshots:** the Lobby screenshot and the Webrcade background (`gallery.png`) show the
  RomM Arena version instead of RomM's `v5.5.2` ([`9cd4f8a`](https://github.com/rhellxt/romm-arena/commit/9cd4f8a)).
- **Lobby avatars:** visitors to the public Lobby see players' profile pictures. They come from
  the new `GET /api/arena/avatars/{user_id}`, which follows the Lobby's access rules and shows a
  visitor only the people online, instead of upstream's endpoint, which needs a session ([`5fdc3da`](https://github.com/rhellxt/romm-arena/commit/5fdc3da)).
- **Login on phones:** the Lobby strip above the sign-in card is compact (smaller cards and chips,
  no card captions), the card's logo, title and spacing shrink, and the whole page scrolls instead
  of pushing the card under the language bar, so pull-to-refresh works ([`b6665ef`](https://github.com/rhellxt/romm-arena/commit/b6665ef)).
- **README:** a screenshot of RomP Netplay hosting and the browser joining, labelled Host and
  Client; the Guide screenshot shows port 8080 ([`9cd4f8a`](https://github.com/rhellxt/romm-arena/commit/9cd4f8a)).
- **Checks:** `npm run typecheck`, mypy and the whole frontend suite pass again. The browser Guest
  narrows values that may be missing, the Arena routes are in the e2e page map, and the upstream
  tests for `AppNav`, `BottomNav`, `AuthLayout`, `router` and `usePageTitle` know the Arena tabs,
  routes, messages and instance title. The mobile Guide tab uses a filled icon like its neighbours ([`ccf666e`](https://github.com/rhellxt/romm-arena/commit/ccf666e)).
- **Login:** the version tag shows the RomM Arena version (such as `0.2.0-dev`), linked to these
  release notes, instead of upstream's `development`. The Lobby header shows the RomM Arena version
  too, instead of RomM's `5.5.2` ([`29ef011`](https://github.com/rhellxt/romm-arena/commit/29ef011), [`5fdc3da`](https://github.com/rhellxt/romm-arena/commit/5fdc3da)).
- **Docs:** avatars, presence, the Netplay reaper and known problems in `docs/arena/` ([`fa418d6`](https://github.com/rhellxt/romm-arena/commit/fa418d6)).

## 0.2.0-dev

2026-12-23. A restyled Lobby, Arena in every RomM language, the RomM Arena logo, and safer Netplay.

- **Netplay:** the lobby lists only rooms for ROMs the user can see, and none without the emulation
  permission; the browser Guest releases held keys and buttons when focus leaves the game, leaves the
  room at once when the Host ends it, and no longer ends the session on a short network drop; chat
  messages use the same player id as the connection ([`95d73e1`](https://github.com/rhellxt/romm-arena/commit/95d73e1)).
- **Lobby:** when closed to the public, it refuses the kiosk guest too; voice chat no longer counts as
  listening to the Jukebox ([`95d73e1`](https://github.com/rhellxt/romm-arena/commit/95d73e1)).
- **Lobby:** player avatars load again, from upstream's `/api/users/<id>/avatar`, with the initial for
  visitors without a session ([`37c4949`](https://github.com/rhellxt/romm-arena/commit/37c4949)).
- **Lobby:** restyled like the community status page: sizes in px (RomM's root is 13px), its colors
  and transparencies, one border color per card, a two-color title and the same spacing. The Netplay
  rooms section is gone, since the Netplay button lists them. Recently added games render again for
  signed-in users (their links used `id` instead of the `rom` route parameter), and a new setting,
  _Show recently added games_, hides them from visitors only. Visitors' Lobby starts at the top
  ([`a904475`](https://github.com/rhellxt/romm-arena/commit/a904475)).
- **Guide:** points to RomP Netplay and its packages (a .zip for Windows; .AppImage, .deb, .rpm and
  .tar.gz for Linux), and starts right under the nav bar ([`4ad03bd`](https://github.com/rhellxt/romm-arena/commit/4ad03bd)).
- **Login:** the card is centred when the public Lobby is off; with it on, the status strip starts at
  the top. The strip's link reads "Public Lobby" ([`23b31ad`](https://github.com/rhellxt/romm-arena/commit/23b31ad), [`315e819`](https://github.com/rhellxt/romm-arena/commit/315e819)).
- **i18n:** Arena's interface is translated into every upstream language, with a test of each file's
  keys, placeholders and plural forms. Arena strings no longer turn into raw keys after a language
  change: they are merged after upstream's `loadLocale`, which replaces a language's bundle
  ([`315e819`](https://github.com/rhellxt/romm-arena/commit/315e819)).
- **About and Changelog:** About describes RomM Arena and credits the RomM release it is based on;
  the Changelog shows these release notes ([`8c78e45`](https://github.com/rhellxt/romm-arena/commit/8c78e45)).
- **Branding:** the RomM Arena logo replaces RomM's, the circle where RomM shows its circle and the
  "RomM Arena / Netplay" wordmark where it shows its name, the Webrcade feed included
  ([`ddefdc8`](https://github.com/rhellxt/romm-arena/commit/ddefdc8)).
- **README:** a "Getting started" section with screenshots, laid out like RomP's; RomM's
  `gallery.png` and `preview.gif` show RomM Arena ([`2e33680`](https://github.com/rhellxt/romm-arena/commit/2e33680)).
- **Tests:** Lobby access and Netplay room visibility, recently added games by setting and session,
  locale parity, release notes parsing ([`4ae726c`](https://github.com/rhellxt/romm-arena/commit/4ae726c), [`a904475`](https://github.com/rhellxt/romm-arena/commit/a904475), [`315e819`](https://github.com/rhellxt/romm-arena/commit/315e819), [`8c78e45`](https://github.com/rhellxt/romm-arena/commit/8c78e45)).
- **Docs:** `GEMINI.md`, `CLAUDE.md` and `docs/arena/`, modelled on RomP Netplay's; reported fixes
  are tested on the test instance before they are committed; translations, Lobby settings, logo,
  About and known problems ([`c3e896f`](https://github.com/rhellxt/romm-arena/commit/c3e896f), [`a0be091`](https://github.com/rhellxt/romm-arena/commit/a0be091), [`28424ec`](https://github.com/rhellxt/romm-arena/commit/28424ec)).
- **CI:** the image workflow uses the current actions, pinned by commit, off the deprecated Node.js
  20 ([`13990a8`](https://github.com/rhellxt/romm-arena/commit/13990a8)); Trunk formatting of the Lobby ([`62a59c9`](https://github.com/rhellxt/romm-arena/commit/62a59c9)).

## 0.1.0-dev

2026-12-20 to 21. The first Arena features, on top of upstream RomM.

- **Arena:** branding, themes, Lobby with rankings, Guide and WebRTC Netplay lobby with browser Guest
  ([`2d0eb2a`](https://github.com/rhellxt/romm-arena/commit/2d0eb2a)).
- **Login:** the status strip is hidden during initial setup and on the other auth pages
  ([`273f6a5`](https://github.com/rhellxt/romm-arena/commit/273f6a5)).
- **Lobby:** the status page becomes the Lobby (`/lobby`), with one Netplay icon, Guest volume at 20%
  and card animations ([`d184c2b`](https://github.com/rhellxt/romm-arena/commit/d184c2b)).
- **Netplay:** voice chat (as RomP netplay.23), `P1` to `P4` chat tags, detection of the Host
  leaving, and the `/netplay/socket.io` path
  ([`3d03ec6`](https://github.com/rhellxt/romm-arena/commit/3d03ec6)).
