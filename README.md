<div align="center">
  <img src=".github/resources/isotipo.png" height="140" alt="RomM Arena">
  <h1>RomM Arena</h1>
  <p><strong>Self-hosted retro arcade fork of <a href="https://github.com/rommapp/romm">RomM</a> with live community dashboard, multi-theme branding, configurable player guide, and native WebRTC Netplay.</strong></p>
  <p>
    <img src="https://img.shields.io/badge/upstream-RomM%205.5.2-8b5cf6" alt="Based on RomM 5.5.2">
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0--only-green" alt="License: AGPL-3.0-only"></a>
    <img src="https://img.shields.io/badge/Netplay-WebRTC%20%2B%20RomP-06b6d4" alt="WebRTC + RomP Netplay">
  </p>
</div>

---

> **Fork Notice:** **RomM Arena** is an independent community fork of **[RomM](https://github.com/rommapp/romm)** (base tag `5.5.2`). All credit for the core ROM manager, metadata scrapers, library UI, save sync, and EmulatorJS integration belongs to the upstream [RomM](https://romm.app) authors and contributors.

## What RomM Arena Adds

RomM Arena keeps all arena extensions isolated under `backend/arena/` and `frontend/src/arena/` (with separate database tables outside Alembic) so upstream RomM updates stay straightforward to track.

- **Multi-Theme & White-Label Branding (`/settings/arena`):** Switch between the built-in **Neon Glass** theme and **RomM Default**, customize instance title, subtitle, and upload a custom logo (applied to the navbar, login screen, favicon, and localized password reset emails).
- **Live Lobby & Activity Rankings (`/lobby`, alias `/status`):** Real-time players online (playing, browsing, listening to Jukebox), library KPIs, Netplay session badges (Host/Guest + slot count), and Daily/Weekly/Monthly activity leaderboards. Optional public access toggle, a toggle that hides the recently added games from visitors, and a live login-screen status strip.
- **Native Netplay Lobby & Zero-ROM WebRTC Guest Player:** Browse all open Netplay rooms from the navigation bar (`GET /api/arena/netplay/rooms`) and join directly in the browser without downloading the ROM. Includes H.264/Opus WebRTC playback, isolated keyboard and gamepad capture, remappable controls, multi-touch mobile gamepad, room chat with `P1`-`P4` tags and floating toasts, voice chat (microphone selector, volume, noise gate, and speaking overlay), a clear "Host ended the stream" screen, and live WebRTC stats HUD.
- **RomP Netplay Compatibility:** Native Client Token (`rmm_...`) authentication for `/netplay/socket.io` Netplay signaling, `/api/netplay/ice-servers`, and flexible `urls: str | list[str]` ICE server configuration for full crossplay between [RomP Netplay](https://github.com/rhellxt/romp-netplay) and browser players.
- **Configurable Player Guide (`/guide`):** Built-in player onboarding, RomP Netplay setup instructions with dynamic server URL copy, RetroAchievements overview, and FAQ. Admins can toggle the entire Guide on/off, customize intro and on-demand streaming notes, and cloud streaming sections auto-hide whenever streaming is disabled in `config.yml`.
- **Streaming Offline Gate & EmulatorJS Audio Fix:** Automatically hides unreachable cloud streaming nodes (such as on-demand GPU hosts) without errors, and fixes EmulatorJS WebAudio volume/mute synchronization during Netplay hosting.
- **Arena UI in every RomM language:** All Arena views and settings are translated into the 20 locales upstream RomM ships (`en_GB` reuses `en_US`); the password reset email is in English and Brazilian Portuguese.

## Quick Start (Docker)

1. Copy [`examples/docker-compose.yml`](examples/docker-compose.yml) to your server and update the passwords and `ROMM_AUTH_SECRET_KEY` (generate with `openssl rand -hex 32`).
2. Start the stack:
   ```bash
   docker compose up -d
   ```
3. Open `http://your-server:8080`, finish the RomM onboarding wizard, and customize your arcade under **User Menu -> Arena Customization**.

## Getting started

1. Sign in as the admin and open **User Menu -> Arena Customization** to name the server, pick a theme, upload a logo and choose what the public Lobby shows.
2. Share the address with your players. The **Lobby** shows who is online and what they play; the **Guide** walks them through playing in the browser or on PC.
3. Install [RomP Netplay](https://github.com/rhellxt/RomP-Netplay/releases) on PC to host a room. Friends join it from the **Netplay** button, right in the browser, without the ROM.

Everything else is RomM: scan your library, fetch metadata and play, as the [RomM docs](https://docs.romm.app) describe.

<!-- markdownlint-disable MD033 -->
<table>
  <tr>
    <td width="64%" align="center">
      <img src=".github/resources/screenshots/arena-lobby.webp" alt="The Lobby with a RomP Netplay host and a browser player in the same room, server stats, activity rankings and recently added games">
    </td>
    <td valign="top">
      <b>A live Lobby</b><br><br>
      Who is online and what they are playing, library stats, daily, weekly and monthly rankings, and the newest games. It can be open to visitors, with a live strip on the login screen.
    </td>
  </tr>
  <tr>
    <td width="64%" align="center">
      <img src=".github/resources/screenshots/arena-guide.webp" alt="The Player Guide explaining browser play and RomP Netplay setup">
    </td>
    <td valign="top">
      <b>A guide for your players</b><br><br>
      How to play in the browser or on PC with RomP Netplay, with your server's address ready to copy, RetroAchievements and an FAQ. Admins can rewrite the intro or hide the Guide.
    </td>
  </tr>
  <tr>
    <td width="64%" align="center">
      <img src=".github/resources/screenshots/arena-netplay.webp" alt="The open Netplay rooms list with a room ready to join">
    </td>
    <td valign="top">
      <b>Netplay in the browser</b><br><br>
      Open rooms from RomP Netplay and EmulatorJS in one list. Join one and play with the host's video and audio, your own controls, chat and voice, without downloading the ROM.
    </td>
  </tr>
  <tr>
    <td width="64%" align="center">
      <img src=".github/resources/screenshots/arena-netplay-host-client.webp" alt="RomP Netplay hosting a game on the right and a browser playing it as a client on the left, with chat">
    </td>
    <td valign="top">
      <b>RomP hosts, the browser plays</b><br><br>
      RomP Netplay runs the game on the host's PC and streams it. A friend plays along from the browser with low latency, sending only their controls, and both sides share the chat.
    </td>
  </tr>
  <tr>
    <td width="64%" align="center">
      <img src=".github/resources/screenshots/arena-settings.webp" alt="Arena Customization with instance identity, logo, theme, public Lobby and Guide settings">
    </td>
    <td valign="top">
      <b>Your server, your brand</b><br><br>
      Server name and subtitle, your own logo, the Neon Glass or RomM theme, and switches for the public Lobby, its recently added games and the Guide.
    </td>
  </tr>
</table>
<!-- markdownlint-restore -->

## Optional: Self-Hosted TURN Server for External Netplay

WebRTC Netplay works directly on LAN or permissive NATs, and uses a TURN relay when players are behind strict NATs or mobile networks.

1. Copy [`examples/docker-compose.turn.yml`](examples/docker-compose.turn.yml) and [`examples/turnserver.conf.example`](examples/turnserver.conf.example) (`turnserver.conf`).
2. Set your public domain/IP and credentials, forward UDP/TCP `3478` and UDP `49152-49252`, and start Coturn:
   ```bash
   docker compose -f docker-compose.turn.yml up -d
   ```
3. Add your STUN/TURN entries to `config/config.yml`:
   ```yaml
   emulatorjs:
     netplay:
       enabled: true
       ice_servers:
         - urls:
             - stun:arcade.example.com:3478
             - turn:arcade.example.com:3478?transport=udp
             - turn:arcade.example.com:3478?transport=tcp
           username: netplay
           credential: CHANGE_ME_STRONG_TURN_PASSWORD
   ```

## Documentation

- [Deployment](docs/arena/deployment.md): Docker image, settings, reverse proxy and TURN.
- [Netplay](docs/arena/netplay.md): lobby, browser Guest, voice, chat and RomP compatibility.
- [Architecture](docs/arena/architecture.md), [development](docs/arena/development.md),
  [troubleshooting](docs/arena/troubleshooting.md) and the [release notes](docs/arena/release-notes.md).
- For AI models and contributors: [GEMINI.md](GEMINI.md) (also read through `CLAUDE.md`).

## Credits & License

- **[RomM](https://github.com/rommapp/romm):** Core self-hosted ROM manager and player.
- **[EmulatorJS](https://github.com/EmulatorJS/EmulatorJS):** Browser emulation and WebRTC Netplay protocol.
- **[RomP](https://github.com/RompEmu/RomP)** & **[RomP Netplay](https://github.com/rhellxt/romp-netplay):** Native PC client with crossplay WebRTC Netplay support.

RomM Arena is licensed under the **GNU Affero General Public License v3.0 only (`AGPL-3.0-only`)**, matching upstream RomM. See [LICENSE](LICENSE) for full terms.
