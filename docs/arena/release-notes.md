# Release notes: project timeline

What changed in RomM Arena, newest first, since the fork began on 2026-12-20 from upstream RomM. It
covers every change, including work users don't see (tests, CI, documentation). The rules that keep
it up to date are in [GEMINI.md](../../GEMINI.md#release-notes-automatic).

| Version                   | Date             | Status                      |
| ------------------------- | ---------------- | --------------------------- |
| [Unreleased](#unreleased) |                  | In progress                 |
| [0.1.0-dev](#010-dev)     | 2026-12-20 to 21 | Image `latest` only, no tag |

## Unreleased

- **Netplay:** the lobby lists only rooms for ROMs the user can see, and none without the emulation
  permission.
- **Netplay:** the browser Guest releases held keys and buttons when focus leaves the game, leaves the
  room at once when the Host ends it, and no longer ends the session on a short network drop.
- **Netplay:** chat messages use the same player id as the connection.
- **Lobby:** when closed to the public, it refuses the kiosk guest too; voice chat no longer counts as
  listening to the Jukebox.
- **Lobby:** player avatars load again. They come from upstream's `/api/users/<id>/avatar` instead of
  a path that doesn't exist, and fall back to the initial for visitors without a session.
- **Tests:** Lobby access and Netplay room visibility; the reset email test expects the Arena title.
- **Docs:** `GEMINI.md`, `CLAUDE.md` and `docs/arena/`, modelled on RomP Netplay's; README describes
  voice chat and the `/netplay/socket.io` path.
- **Docs:** fixes the developer reports are tested on the test instance before they are committed.
- **CI:** the image workflow uses the current actions (checkout v7, Docker actions v4 to v7), pinned by
  commit as upstream does, so it no longer runs on the deprecated Node.js 20.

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
