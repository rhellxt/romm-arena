# Netplay

Arena keeps upstream RomM's Netplay signaling (`/netplay/socket.io`, EmulatorJS's `netplay.js`) and
adds three things: Client Token authentication for native clients, a global room lobby, and a
browser Guest that plays a Host's stream without downloading the ROM. The other side is usually
[RomP Netplay](https://github.com/rhellxt/RomP-Netplay), whose
[netplay.md](https://github.com/rhellxt/RomP-Netplay/blob/main/docs/netplay.md) describes the same
protocol from the Host's side.

## Pieces

| Where                                                                         | Role                                                                                      |
| ----------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| `backend/endpoints/sockets/netplay.py`                                        | Upstream signaling: rooms, `users-updated`, `webrtc-signal`, `data-message`               |
| `backend/arena/netplay_auth.py`                                               | Accepts a Client Token on connect, from `Authorization: Bearer` or Socket.IO `auth.token` |
| `backend/arena/status_service.py`                                             | `list_open_netplay_rooms`: every room, filtered by visibility, with ROM and platform data |
| `GET /api/arena/netplay/rooms`                                                | The lobby's list                                                                          |
| `GET /api/netplay/ice-servers`                                                | STUN/TURN servers for native clients                                                      |
| `frontend/src/arena/components/NetplayLobbyModal.vue`, `netplayLobbyStore.ts` | Lobby opened from the navigation bar                                                      |
| `frontend/src/arena/components/NetplayGuestPlayer.vue`                        | Browser Guest                                                                             |

## Authentication

A browser uses its session cookie, as upstream does. A native client sends a Client Token
(`rmm_...`). When the cookie gives no user, `authenticate_netplay_bearer` checks the token and the
session keeps the user and **the token's scopes**; joining a room then needs `roms.read` in those
scopes, and the ROM has to be visible to the user.

## Lobby

`GET /api/arena/netplay/rooms` returns every open room whose `game_id` is a ROM the caller can see.
Rooms for hidden ROMs, for ROMs that no longer exist and with a non-numeric `game_id` are left out.
A user without the emulation permission gets an empty list. The kiosk guest and anonymous callers
get 401.

## Connecting (browser Guest)

```mermaid
sequenceDiagram
  participant H as Host (RomP or EmulatorJS)
  participant R as RomM Arena
  participant G as Browser Guest
  G->>R: GET /api/arena/netplay/rooms
  G->>R: GET /api/config (ICE servers)
  G->>R: join-room (ack within 8 s)
  R-->>H: users-updated
  H->>R: webrtc-signal (offer)
  R-->>G: offer
  G->>R: webrtc-signal (answer)
  R-->>H: answer
  Note over H,G: ICE candidates both ways
  H->>G: video, audio, voice
  G->>H: controls (inputs), voice
```

- Endpoint: `/netplay/socket.io/?EIO=4&transport=websocket`.
- ICE servers come from `EJS_NETPLAY_ICE_SERVERS` in `GET /api/config`; without them the Guest uses
  Google's public STUN.
- The Host makes the offer. If none has arrived 2.5 s after joining, the Guest sends
  `webrtc-signal` with `requestRenegotiate: true`.
- The player's index is the position of its `userid` in the roster's key order (ack of `join-room`,
  then `users-updated`). The Host is P1. Don't sort the roster.
- The Guest's `userid` is `<user id>-<5 random characters>`, kept for the whole session and also
  used as the chat sender.

## Media and channels

- Video H.264 and game audio Opus come from the Host. The Guest's volume starts at 20%.
- **`inputs`** DataChannel, JSON:

| Message                                | Direction     | Use                                    |
| -------------------------------------- | ------------- | -------------------------------------- |
| `{"player":1,"index":8,"value":1}`     | Guest to Host | Button or analog stick                 |
| `{"type":"host-info","encoder":"..."}` | Host to Guest | Encoder in use, shown in the stats HUD |
| `{"type":"voice-speaking",...}`        | Host to Guest | Who is speaking                        |
| `{"type":"host-left"}`                 | Host to Guest | The Host ended the room                |

The indices are those of RomP's table (0 to 15 libretro buttons, 16 to 23 analog directions).

- **Voice**: the browser uses a second audio transceiver (`romp-voice`), set to `sendrecv` before the
  answer, and swaps the microphone track in and out. Microphone selector, gain and noise gate are
  local.
- **Stats** (the HUD's Stats button) reads `getStats()` every second: resolution and fps; ping and
  bitrate; video and audio codecs and packets lost; connection state, protocol and candidate type
  (`relay (TURN)` when the coturn relays it); and the Host's encoder from `host-info`.
- **Chat** goes through RomM (`data-message` with `chat-message`), with `P1` to `P4` tags.

## Controls

- Keyboard and gamepad are captured only while the player is open; `navigator.getGamepads` is
  hidden from the rest of the page during the session, and gamepads are polled every 16 ms.
- Every input the Host sees as pressed is tracked. When the window loses focus, a text field gets
  focus or the controls panel opens, all of them are released, because the browser sends no `keyup`
  once focus leaves the game.

## Failures

| Failure                                     | What happens                                                                                                                                                              |
| ------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Wrong room password                         | The `join-room` ack carries an error; the Guest shows it                                                                                                                  |
| No offer from the Host                      | Asks to renegotiate after 2.5 s                                                                                                                                           |
| Short network drop (`disconnected`)         | Nothing; WebRTC recovers or turns `failed`                                                                                                                                |
| WebRTC `failed` or `closed`, or `host-left` | End screen "Host ended the stream"; the Guest closes its socket and peer at once, so it doesn't become the room's Host                                                    |
| Socket to RomM closes                       | "Disconnected" overlay; no automatic reconnection                                                                                                                         |
| RomM restarts during a game                 | Every socket dies without leaving its room. Within about 2 minutes the Netplay reaper removes those players, empty rooms disappear, and players open or join a room again |
| No microphone, or no permission             | Message in the voice panel; the rest goes on                                                                                                                              |
| `GET /api/config` fails                     | Google's public STUN                                                                                                                                                      |

## Keeping RomP compatible

A change to any of the following must be made in RomP Netplay too, in `crates/romp-netplay`
(`protocol.rs`, `input.rs`, `socketio.rs`) and in the web player of
`scripts/patch_romm_netplay_token.py`:

- Socket.IO event names and payloads (`join-room`, `users-updated`, `webrtc-signal`, `data-message`);
- the `inputs` messages and indices;
- the voice transceiver and the `voice-speaking` and `host-left` messages;
- Client Token handling on the socket.
