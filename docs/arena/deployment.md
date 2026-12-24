# Deployment

RomM Arena runs exactly like RomM: one container with the app, plus a database. Upstream's
[documentation](https://docs.romm.app) covers the library, metadata providers and `config.yml`; this
page covers what Arena adds.

## Image

`ghcr.io/rhellxt/romm-arena`, built by `.github/workflows/docker-arena.yml` from `docker/Dockerfile`
for `linux/amd64`.

| Tag              | When it is built     |
| ---------------- | -------------------- |
| `latest`, `main` | Every push to `main` |
| `X.Y.Z`, `X.Y`   | A `vX.Y.Z` tag       |

## Docker Compose

1. Copy `examples/docker-compose.yml`. Change every `CHANGE_ME_*` value; generate
   `ROMM_AUTH_SECRET_KEY` with `openssl rand -hex 32`.
2. `docker compose up -d`, then open `http://<server>:8080` and finish RomM's setup wizard.
3. Customize the instance in **User menu > Arena Customization** (`/settings/arena`).

The volumes are upstream's (`/romm/resources`, `/romm/library`, `/romm/assets`, `/romm/config`,
`/redis-data`). Arena's tables are created in the same database at startup; its logo is stored under
`/romm/resources/arena/`.

## Settings

Stored in the database and changed by an admin in `/settings/arena`:

| Setting                                  | Default             | Effect                                                                   |
| ---------------------------------------- | ------------------- | ------------------------------------------------------------------------ |
| Instance title and subtitle              | `RomM Arena`, empty | Navigation bar, login screen, page title, reset email, link previews     |
| Theme                                    | `neon`              | `neon` (Neon Glass) or `default` (RomM's look)                           |
| Logo                                     | none                | Navigation bar, login screen, favicon and link previews                  |
| Public Lobby                             | on                  | When off, `/lobby` and the login strip need a signed-in user             |
| Recently added games in the public Lobby | on                  | When off, visitors don't see the newest games; signed-in users always do |
| Number of recent games                   | 28                  | How many of the newest games the Lobby lists: 7, 14, 21 or 28            |
| Guide                                    | on                  | Shows `/guide`                                                           |
| Guide streaming sections                 | on, on-demand off   | Shown only when streaming is set up in `config.yml`                      |
| Guide custom texts                       | empty               | Intro and streaming note                                                 |

### Link previews

Chat apps and social networks don't run JavaScript, so nginx puts the instance's title, subtitle
and logo into the page as `og:` tags. The logo's address is built from `ROMM_BASE_URL`; set it to
the public address (with the port, if it isn't 443) or the preview shows no image. Some apps don't
show SVG previews: use a PNG, JPEG or WebP logo for them.

## Netplay network

- Turn Netplay on in `config/config.yml` (`emulatorjs.netplay.enabled: true`).
- **Reverse proxy**: `/netplay/socket.io/` and `/ws/` need WebSocket. In nginx:

  ```nginx
  proxy_http_version 1.1;
  proxy_set_header Upgrade $http_upgrade;
  proxy_set_header Connection "upgrade";
  ```

- **HTTPS**: outside `localhost`, browsers only allow the microphone on a secure page, so voice chat
  needs HTTPS.
- **STUN/TURN**: direct connections work on a LAN and on permissive NATs. Behind symmetric NAT,
  CGNAT or mobile networks, players need a TURN relay.

### TURN with Coturn

1. Copy `examples/docker-compose.turn.yml` and `examples/turnserver.conf.example` (as
   `turnserver.conf`). Set the public address and the credentials.
2. Open UDP/TCP `3478` and UDP `49152-49252` on the firewall and router.
3. `docker compose -f docker-compose.turn.yml up -d`.
4. Add the servers to `config/config.yml`; `urls` takes one value or a list:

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

Browsers read these servers from `GET /api/config`; RomP Netplay also reads
`GET /api/netplay/ice-servers`.

## RomP Netplay

RomP connects with a Client Token, which Arena accepts natively: no patch is needed on this server,
unlike stock RomM 5.5.x. Pair RomP with the server in its settings.
