# Release notes: project timeline

What changed in RomM Arena, newest first, since the fork began on 2026-12-20 from upstream RomM. It
covers every change, including work users don't see (tests, CI, documentation). The rules that keep
it up to date are in [GEMINI.md](../../GEMINI.md#release-notes-automatic).

| Version                   | Date             | Status                      |
| ------------------------- | ---------------- | --------------------------- |
| [Unreleased](#unreleased) |                  | In progress                 |
| [0.2.0-dev](#020-dev)     | 2026-12-23       | Image `latest` only, no tag |
| [0.1.0-dev](#010-dev)     | 2026-12-20 to 21 | Image `latest` only, no tag |

## Unreleased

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
