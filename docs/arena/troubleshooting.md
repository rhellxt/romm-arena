# Troubleshooting

## Where the logs are

| Source             | Place                                                                      |
| ------------------ | -------------------------------------------------------------------------- |
| RomM Arena backend | `docker logs romm-arena` (Arena lines come from the same logger as RomM's) |
| Browser Guest      | The browser's developer console, and the stats HUD inside the player       |
| Coturn             | `docker logs romm-arena-coturn`                                            |
| CI                 | GitHub > Actions                                                           |

Logs can contain your server's address, usernames and game names: look through them before sharing.

## Lobby and settings

| Symptom                                                  | Likely cause                                                                     | What to do                                   |
| -------------------------------------------------------- | -------------------------------------------------------------------------------- | -------------------------------------------- |
| `/lobby` asks visitors to sign in                        | _Public Lobby_ is off                                                            | Turn it on in `/settings/arena`, or sign in  |
| A kiosk visitor can't see the closed Lobby               | Expected: the kiosk guest isn't a signed-in player                               | Turn _Public Lobby_ on                       |
| A player shows an initial instead of the photo           | No avatar uploaded, or the viewer has no session (the avatar endpoint needs one) | Upload an avatar in the profile; sign in     |
| Visitors don't see "Recently added"                      | _Show recently added games_ is off (it only hides them from visitors)            | Turn it on in `/settings/arena`              |
| A player is missing from "online"                        | No heartbeat for 65 s (tab closed or asleep)                                     | Reopen the tab; it shows up within 25 s      |
| Rankings don't grow                                      | The collector isn't running, or the player isn't in `playing` state              | Look for collector errors in the backend log |
| Logo upload refused                                      | Over 2 MB, or not PNG, JPEG, WebP, SVG or ICO                                    | Use a smaller or supported file              |
| The Changelog says it couldn't load releases             | The browser can't reach `raw.githubusercontent.com` (offline or blocked)         | Open the release notes on GitHub             |
| The Changelog lacks the newest changes                   | It reads `main` on GitHub: it shows what is pushed, not the running build        | Expected; it catches up after the push       |
| A streaming node is missing from the Guide or the player | Its broker didn't answer the health probe (cached 20 s)                          | Start the node; it reappears within 20 s     |

## Netplay

| Symptom                                                                | Likely cause                                                              | What to do                                                                      |
| ---------------------------------------------------------------------- | ------------------------------------------------------------------------- | ------------------------------------------------------------------------------- |
| The lobby shows no rooms although a game is hosted                     | The ROM is hidden from you, or you lack the emulation permission          | Check the user's permissions and the ROM's visibility                           |
| Timeout or "Disconnected" right after joining                          | The proxy doesn't pass WebSocket on `/netplay/socket.io/`                 | Fix the proxy ([deployment.md](deployment.md#netplay-network))                  |
| Joins the room but no video                                            | Restrictive NAT or CGNAT                                                  | Set up TURN ([deployment.md](deployment.md#turn-with-coturn))                   |
| "Host ended the stream"                                                | The Host left, or WebRTC failed for good                                  | Join again once the Host reopens the room                                       |
| Rooms from before a RomM restart stay in the lobby and can't be played | Their sockets died with the restart                                       | Wait about 2 minutes: the Netplay reaper removes them. Then open the room again |
| Guest almost silent                                                    | Guest volume starts at 20%                                                | Raise the volume in the player                                                  |
| No microphone offered                                                  | Page without HTTPS, or permission denied                                  | Serve over HTTPS; allow the microphone                                          |
| RomP can't open or join a room                                         | Token revoked or without `roms.read`, or the ROM is hidden from that user | Pair RomP again; check permissions                                              |

## Development

| Symptom                                                | What to do                                                                                           |
| ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------- |
| `uv: command not found`, wrong Python or Node          | `scripts/dev-setup.sh`                                                                               |
| Every backend test errors with `Can't locate revision` | Another checkout migrated `romm_test`; see `AGENTS.md` on worktrees and `ROMM_TEST_DB_TAG`           |
| A new Arena column doesn't exist in the database       | `create_all` doesn't alter tables; add a safe `ALTER` step ([GEMINI.md](../../GEMINI.md#invariants)) |

## Known problems

Checked on 2026-12-24:

- **A push to `main` runs no tests or lint.** Upstream's workflows listen to `master`; on `main`
  only the image build runs. Run the checks locally, or use a PR.
- **No automatic reconnection.** When the browser Guest's socket to RomM closes, it shows
  "Disconnected" and has to join again.
- **Arena code doesn't pass every upstream lint check yet.** `npm run typecheck`, mypy and the
  frontend tests pass, but Trunk reports colors written as literals instead of tokens and layout
  media queries in the Arena views (110 in all: `ArenaGuide.vue` 49, `LoginStatusWidget.vue` 27,
  `ArenaStatus.vue` 22, `ArenaSettings.vue` 12), plus literals, raw `localStorage` and
  accessibility warnings in `NetplayGuestPlayer.vue`. The image still builds, since the Docker
  build doesn't run Trunk, but a pull request will fail it.
- **5 upstream `RDateField` tests fail on a machine whose locale isn't English.** They expect
  English month and weekday names. Run the suite with `LANG=en_US.UTF-8 LC_ALL=en_US.UTF-8`.
- **No Arena release yet.** The version is `0.2.0-dev` and no `v*` tag exists; the image is
  `latest`/`main`.
