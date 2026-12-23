<script setup lang="ts">
import { storeToRefs } from "pinia";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useI18n } from "vue-i18n";
import { useRouter } from "vue-router";
import { useArenaStore } from "@/arena/store";
import { RIcon } from "@/lib";
import { ROUTES } from "@/plugins/routeNames";
import storeAuth from "@/stores/auth";

interface PlayerNetplayBadge {
  role: "host" | "guest";
  room_name: string;
  session_id: string;
  current_players: number;
  max_players: number;
  has_password: boolean;
}

interface PlayingPlayer {
  username: string;
  avatar_url: string | null;
  rom_id: number | null;
  rom_name: string;
  platform_slug: string;
  platform_name: string;
  cover_url: string | null;
  device_type: string;
  started_at: string | null;
  netplay?: PlayerNetplayBadge;
}

interface ListeningPlayer {
  username: string;
  avatar_url: string | null;
  track_title: string;
  rom_name: string;
  platform_slug: string;
}

interface BrowsingPlayer {
  username: string;
  avatar_url: string | null;
}

interface NetplayRoomItem {
  session_id: string;
  room_name: string;
  game_id: number;
  rom_name: string;
  platform_slug: string;
  host_name: string;
  current_players: number;
  max_players: number;
  has_password: boolean;
}

interface RecentRomItem {
  id: number;
  name: string;
  platform_slug: string;
  platform_name: string;
  cover_url: string | null;
}

interface StatusPayload {
  online: boolean;
  uptime_seconds: number;
  instance_title: string;
  instance_subtitle: string;
  logo_url: string | null;
  kpis: {
    roms: number;
    platforms: number;
    saves: number;
    states: number;
    users: number;
    library_size_bytes: number;
  };
  players_playing: PlayingPlayer[];
  players_listening: ListeningPlayer[];
  players_browsing: BrowsingPlayer[];
  netplay_rooms: NetplayRoomItem[];
  recent_roms: RecentRomItem[];
}

interface RankingBucket {
  top_players: Array<{
    username: string;
    minutes: number;
    unique_games?: number;
  }>;
  top_games: Array<{
    rom_id: number;
    rom_name: string;
    platform_slug: string;
    platform_name: string;
    minutes: number;
    unique_players?: number;
  }>;
}

interface RankingsPayload {
  daily: RankingBucket;
  weekly: RankingBucket;
  monthly: RankingBucket;
  user_total_minutes: number | null;
}

const { t } = useI18n();
const router = useRouter();
const authStore = storeAuth();
const { user } = storeToRefs(authStore);
const arenaStore = useArenaStore();
const { config } = storeToRefs(arenaStore);

// The kiosk guest (id -1) is an anonymous visitor, not a signed-in player.
const isAllowed = computed(
  () =>
    config.value.public_status_enabled ||
    (user.value !== null && user.value.id >= 0),
);

const status = ref<StatusPayload | null>(null);
const rankings = ref<RankingsPayload | null>(null);
const rankTab = ref<"daily" | "weekly" | "monthly">("daily");
const failedIcons = ref<Record<string, boolean>>({});
// Keyed by URL: a visitor without a session gets 401 from the avatar endpoint.
const failedAvatars = ref<Record<string, boolean>>({});

function onAvatarError(url: string | null): void {
  if (url) failedAvatars.value[url] = true;
}
let pollTimer: number | null = null;

function formatUptime(seconds: number): string {
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  const mins = Math.floor((seconds % 3600) / 60);
  if (days > 0) return `${days}d ${hours}h ${mins}m`;
  if (hours > 0) return `${hours}h ${mins}m`;
  return `${Math.max(1, mins)}m`;
}

function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return "0 MB";
  const gb = bytes / (1024 * 1024 * 1024);
  if (gb >= 1) return `${gb.toFixed(2)} GB`;
  const mb = bytes / (1024 * 1024);
  return `${mb.toFixed(1)} MB`;
}

function formatMinutes(minutes: number): string {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h > 0) return `${h}h ${m}m`;
  return `${m}m`;
}

function elapsedLabel(iso: string | null): string {
  if (!iso) return "";
  const ms = Date.now() - new Date(iso).getTime();
  if (!Number.isFinite(ms) || ms < 0) return "";
  const mins = Math.floor(ms / 60000);
  if (mins < 1) return "<1 min";
  return `${mins} min`;
}

const playingCount = computed(() => status.value?.players_playing.length ?? 0);
const browsingCount = computed(
  () =>
    (status.value?.players_browsing.length ?? 0) +
    (status.value?.players_listening.length ?? 0),
);
const totalOnline = computed(() => playingCount.value + browsingCount.value);

const activeRanking = computed<RankingBucket>(() => {
  if (!rankings.value) return { top_players: [], top_games: [] };
  return rankings.value[rankTab.value];
});

const maxPlayerMinutes = computed(() =>
  Math.max(1, ...activeRanking.value.top_players.map((p) => p.minutes)),
);
const maxGameMinutes = computed(() =>
  Math.max(1, ...activeRanking.value.top_games.map((g) => g.minutes)),
);

const periodLabelKey = computed(() => {
  if (rankTab.value === "daily") return "arena.rankings.todayUpper";
  if (rankTab.value === "weekly") return "arena.rankings.weekUpper";
  return "arena.rankings.monthUpper";
});

async function refresh(): Promise<void> {
  if (!isAllowed.value) {
    await router.replace({ name: ROUTES.LOGIN });
    return;
  }
  try {
    const [statusResp, rankingsResp] = await Promise.all([
      fetch("/api/arena/status", { credentials: "include" }),
      fetch("/api/arena/rankings", { credentials: "include" }),
    ]);
    if (statusResp.status === 401 || statusResp.status === 403) {
      await router.replace({ name: ROUTES.LOGIN });
      return;
    }
    if (!statusResp.ok) {
      return;
    }
    status.value = (await statusResp.json()) as StatusPayload;
    if (rankingsResp.ok) {
      rankings.value = (await rankingsResp.json()) as RankingsPayload;
    }
  } catch {
    // Keep last known status snapshot on transient network errors.
  }
}

function onIconError(slug: string): void {
  failedIcons.value[slug] = true;
}

onMounted(() => {
  if (!isAllowed.value) {
    void router.replace({ name: ROUTES.LOGIN });
    return;
  }
  void refresh();
  pollTimer = window.setInterval(() => {
    void refresh();
  }, 30_000);
});

onBeforeUnmount(() => {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer);
    pollTimer = null;
  }
});
</script>

<template>
  <div
    v-if="isAllowed"
    class="arena-status-shell"
    :class="{ 'arena-status-shell--default': config.theme !== 'neon' }"
  >
    <div
      v-if="config.theme !== 'neon'"
      class="arena-status-default-bg"
      aria-hidden="true"
    />

    <div
      class="arena-status-page"
      :class="{ 'arena-status-page--with-nav': Boolean(user) }"
    >
      <!-- Status dashboard header -->
      <header class="arena-balcao-head">
        <div class="arena-balcao-head__brand">
          <img
            :src="config.logo_url || '/assets/isotipo.svg'"
            :alt="config.instance_title"
            class="arena-balcao-head__logo"
          />
          <div>
            <h1 class="arena-balcao-head__title">
              {{ config.instance_title }}
            </h1>
            <p v-if="config.instance_subtitle" class="arena-balcao-head__sub">
              {{ config.instance_subtitle }}
            </p>
            <span class="arena-balcao-head__ver">v5.5.2</span>
          </div>
        </div>

        <div class="arena-balcao-head__right">
          <span class="arena-status-pill arena-status-pill--online">
            <span class="arena-dot" />
            <strong>{{ t("arena.status.serverOnline") }}</strong>
            <span v-if="status" class="arena-muted">
              · {{ t("arena.status.uptime") }}
              {{ formatUptime(status.uptime_seconds) }}
            </span>
          </span>

          <span
            v-if="rankings && rankings.user_total_minutes !== null && user"
            class="arena-status-pill arena-status-pill--accent"
          >
            <RIcon icon="mdi-trophy-outline" :size="14" />
            {{ t("arena.status.yourPlaytime") }}:
            <strong>{{ formatMinutes(rankings.user_total_minutes) }}</strong>
          </span>

          <router-link
            v-if="!user"
            :to="{ name: ROUTES.LOGIN }"
            class="arena-login-btn"
            :class="{ 'arena-login-btn--neon': config.theme === 'neon' }"
          >
            <RIcon icon="mdi-login" :size="15" />
            <span>{{ t("login.login") }}</span>
          </router-link>
        </div>
      </header>

      <template v-if="status">
        <!-- 4 KPI Cards -->
        <section class="arena-kpi-row">
          <div
            class="arena-kpi-box arena-kpi-box--cyan r-card-fade"
            style="--card-fade-i: 0"
          >
            <span class="arena-kpi-box__label">
              {{ t("arena.status.onlinePlayersUpper") }}
            </span>
            <strong class="arena-kpi-box__val">{{ totalOnline }}</strong>
            <span class="arena-kpi-box__sub">
              {{ t("arena.status.playing") }}: {{ playingCount }} ·
              {{ t("arena.status.inLibrary") }}: {{ browsingCount }}
            </span>
          </div>

          <div
            class="arena-kpi-box arena-kpi-box--magenta r-card-fade"
            style="--card-fade-i: 1"
          >
            <span class="arena-kpi-box__label">
              {{ t("arena.status.gamesUpper") }}
            </span>
            <strong class="arena-kpi-box__val">{{ status.kpis.roms }}</strong>
            <span class="arena-kpi-box__sub">
              {{ t("arena.status.saves") }}: {{ status.kpis.saves }} ·
              {{ t("arena.status.statesShort") }}: {{ status.kpis.states }}
            </span>
          </div>

          <div
            class="arena-kpi-box arena-kpi-box--cyan r-card-fade"
            style="--card-fade-i: 2"
          >
            <span class="arena-kpi-box__label">
              {{ t("arena.status.platformsUpper") }}
            </span>
            <strong class="arena-kpi-box__val">
              {{ status.kpis.platforms }}
            </strong>
            <span class="arena-kpi-box__sub">
              {{ t("arena.status.catalogedSystems") }}
            </span>
          </div>

          <div
            class="arena-kpi-box arena-kpi-box--purple r-card-fade"
            style="--card-fade-i: 3"
          >
            <span class="arena-kpi-box__label">
              {{ t("arena.status.libraryUpper") }}
            </span>
            <strong class="arena-kpi-box__val">
              {{ formatBytes(status.kpis.library_size_bytes) }}
            </strong>
            <span class="arena-kpi-box__sub">
              {{ t("arena.status.diskSpace") }}
            </span>
          </div>
        </section>

        <!-- Online Players -->
        <section class="arena-section">
          <div class="arena-section__head">
            <h2>
              {{ t("arena.status.onlineNow") }}
              <span class="arena-count-badge">{{ totalOnline }}</span>
            </h2>
          </div>

          <div v-if="totalOnline === 0" class="arena-empty-box">
            {{ t("arena.status.noOneOnline") }}
          </div>

          <div v-else class="arena-online-stack">
            <div
              v-if="status.players_playing.length > 0"
              class="arena-playing-grid"
            >
              <div
                v-for="p in status.players_playing"
                :key="`play-${p.username}`"
                class="arena-play-card"
              >
                <div
                  v-if="p.cover_url"
                  class="arena-play-card__bg"
                  :style="{ backgroundImage: `url(${p.cover_url})` }"
                />
                <div class="arena-play-card__top">
                  <div class="arena-play-badges">
                    <span class="arena-play-badge">
                      <span class="arena-dot arena-dot--sm" />
                      {{ t("arena.status.playingBadge") }}
                    </span>
                    <span v-if="p.netplay" class="arena-netplay-pill">
                      NETPLAY ·
                      {{
                        p.netplay.role === "host"
                          ? t("arena.status.netplayHost")
                          : t("arena.status.netplayGuest")
                      }}
                      ({{ p.netplay.current_players }}/{{
                        p.netplay.max_players
                      }})
                    </span>
                  </div>
                  <span class="arena-play-meta">
                    {{ p.device_type }}
                    <template v-if="elapsedLabel(p.started_at)">
                      · {{ elapsedLabel(p.started_at) }}
                    </template>
                  </span>
                </div>
                <div class="arena-play-card__body">
                  <div class="arena-avatar-ring">
                    <img
                      v-if="p.avatar_url && !failedAvatars[p.avatar_url]"
                      :src="p.avatar_url"
                      :alt="p.username"
                      @error="onAvatarError(p.avatar_url)"
                    />
                    <span v-else>{{
                      p.username.slice(0, 1).toUpperCase()
                    }}</span>
                  </div>
                  <div class="arena-play-card__info">
                    <strong class="arena-play-card__user">{{
                      p.username
                    }}</strong>
                    <div class="arena-play-card__game">{{ p.rom_name }}</div>
                    <div class="arena-play-card__plat">
                      <img
                        v-if="p.platform_slug && !failedIcons[p.platform_slug]"
                        :src="`/assets/platforms/${p.platform_slug}.svg`"
                        :alt="p.platform_name"
                        class="arena-plat-icon"
                        @error="onIconError(p.platform_slug)"
                      />
                      <RIcon v-else icon="mdi-gamepad-variant" :size="14" />
                      <span>{{ p.platform_name || p.platform_slug }}</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div
              v-if="
                status.players_listening.length > 0 ||
                status.players_browsing.length > 0
              "
              class="arena-playing-grid"
            >
              <div
                v-for="l in status.players_listening"
                :key="`lst-${l.username}`"
                class="arena-browse-card arena-browse-card--listening"
              >
                <span class="arena-browse-badge arena-browse-badge--listening">
                  <RIcon icon="mdi-music-note" :size="13" />
                  {{ t("arena.status.listening").toUpperCase() }}
                </span>
                <div class="arena-play-card__body">
                  <div class="arena-avatar-ring arena-avatar-ring--magenta">
                    <img
                      v-if="l.avatar_url && !failedAvatars[l.avatar_url]"
                      :src="l.avatar_url"
                      :alt="l.username"
                      @error="onAvatarError(l.avatar_url)"
                    />
                    <span v-else>{{
                      l.username.slice(0, 1).toUpperCase()
                    }}</span>
                  </div>
                  <div class="arena-play-card__info">
                    <strong class="arena-play-card__user">{{
                      l.username
                    }}</strong>
                    <div class="arena-play-card__plat">
                      {{ l.track_title || t("arena.status.listening") }}
                    </div>
                  </div>
                </div>
              </div>

              <div
                v-for="b in status.players_browsing"
                :key="`br-${b.username}`"
                class="arena-browse-card"
              >
                <span class="arena-browse-badge">
                  <span class="arena-dot arena-dot--cyan" />
                  {{ t("arena.status.browsing").toUpperCase() }}
                </span>
                <div class="arena-play-card__body">
                  <div class="arena-avatar-ring arena-avatar-ring--cyan">
                    <img
                      v-if="b.avatar_url && !failedAvatars[b.avatar_url]"
                      :src="b.avatar_url"
                      :alt="b.username"
                      @error="onAvatarError(b.avatar_url)"
                    />
                    <span v-else>{{
                      b.username.slice(0, 1).toUpperCase()
                    }}</span>
                  </div>
                  <div class="arena-play-card__info">
                    <strong class="arena-play-card__user">{{
                      b.username
                    }}</strong>
                    <div class="arena-play-card__plat">
                      {{ config.instance_title }}
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- Netplay Rooms -->
        <section v-if="status.netplay_rooms.length > 0" class="arena-section">
          <div class="arena-section__head">
            <h2>
              {{ t("arena.status.netplayRooms") }}
              <span class="arena-count-badge">
                {{ status.netplay_rooms.length }}
              </span>
            </h2>
          </div>
          <div class="arena-netplay-grid">
            <div
              v-for="room in status.netplay_rooms"
              :key="room.session_id"
              class="arena-netplay-card"
            >
              <div class="arena-netplay-card__top">
                <strong>{{ room.room_name }}</strong>
                <span class="arena-status-pill">
                  <RIcon
                    v-if="room.has_password"
                    icon="mdi-lock-outline"
                    :size="13"
                  />
                  {{ room.current_players }}/{{ room.max_players }}
                </span>
              </div>
              <div class="arena-muted">
                {{ room.rom_name || `ROM #${room.game_id}` }} ·
                {{ room.host_name }}
              </div>
            </div>
          </div>
        </section>

        <!-- Rankings with Neon Gradient Bars -->
        <section class="arena-section">
          <div class="arena-section__head">
            <h2>{{ t("arena.rankings.title") }}</h2>
            <div class="arena-tabs">
              <button
                v-for="tab in ['daily', 'weekly', 'monthly'] as const"
                :key="tab"
                type="button"
                class="arena-tab"
                :class="{
                  'arena-tab--active': rankTab === tab,
                  'arena-tab--neon': config.theme === 'neon',
                }"
                @click="rankTab = tab"
              >
                {{ t(`arena.rankings.${tab}`) }}
              </button>
            </div>
          </div>

          <div class="arena-rankings-grid">
            <div
              class="arena-rank-card arena-rank-card--cyan r-card-fade"
              style="--card-fade-i: 2"
            >
              <div class="arena-rank-card__head">
                <span>{{ t("arena.rankings.topPlayers") }}</span>
                <span>{{ t(periodLabelKey) }}</span>
              </div>
              <p
                v-if="activeRanking.top_players.length === 0"
                class="arena-muted"
              >
                {{ t("arena.rankings.empty") }}
              </p>
              <ol v-else class="arena-rank-list">
                <li
                  v-for="(item, idx) in activeRanking.top_players"
                  :key="item.username"
                  class="arena-rank-row"
                >
                  <div class="arena-rank-row__top">
                    <span
                      class="arena-rank-badge"
                      :class="`arena-rank-badge--${idx + 1}`"
                    >
                      #{{ idx + 1 }}
                    </span>
                    <div class="arena-rank-row__info">
                      <strong class="arena-rank-row__name">
                        {{ item.username }}
                      </strong>
                      <span
                        v-if="item.unique_games"
                        class="arena-rank-row__sub"
                      >
                        {{ t("arena.rankings.uniqueGames", item.unique_games) }}
                      </span>
                    </div>
                    <strong
                      class="arena-rank-row__val"
                      :class="idx === 0 ? 'arena-val--cyan' : 'arena-val--cyan'"
                    >
                      {{ formatMinutes(item.minutes) }}
                    </strong>
                  </div>
                  <div class="arena-rank-bar">
                    <div
                      class="arena-rank-bar__fill"
                      :style="{
                        width: `${Math.max(6, (item.minutes / maxPlayerMinutes) * 100)}%`,
                      }"
                    />
                  </div>
                </li>
              </ol>
            </div>

            <div
              class="arena-rank-card arena-rank-card--magenta r-card-fade"
              style="--card-fade-i: 3"
            >
              <div class="arena-rank-card__head">
                <span>{{ t("arena.rankings.topGames") }}</span>
                <span>{{ t(periodLabelKey) }}</span>
              </div>
              <p
                v-if="activeRanking.top_games.length === 0"
                class="arena-muted"
              >
                {{ t("arena.rankings.empty") }}
              </p>
              <ol v-else class="arena-rank-list">
                <li
                  v-for="(item, idx) in activeRanking.top_games"
                  :key="item.rom_id"
                  class="arena-rank-row"
                >
                  <div class="arena-rank-row__top">
                    <span
                      class="arena-rank-badge"
                      :class="`arena-rank-badge--${idx + 1}`"
                    >
                      #{{ idx + 1 }}
                    </span>
                    <div class="arena-rank-row__info">
                      <strong class="arena-rank-row__name">
                        {{ item.rom_name }}
                      </strong>
                      <span class="arena-rank-row__sub">
                        {{ item.platform_name }}
                        <template v-if="item.unique_players">
                          ·
                          {{
                            t(
                              "arena.rankings.uniquePlayers",
                              item.unique_players,
                            )
                          }}
                        </template>
                      </span>
                    </div>
                    <strong class="arena-rank-row__val arena-val--magenta">
                      {{ formatMinutes(item.minutes) }}
                    </strong>
                  </div>
                  <div class="arena-rank-bar">
                    <div
                      class="arena-rank-bar__fill"
                      :style="{
                        width: `${Math.max(6, (item.minutes / maxGameMinutes) * 100)}%`,
                      }"
                    />
                  </div>
                </li>
              </ol>
            </div>
          </div>
        </section>

        <!-- Recent ROMs -->
        <section v-if="status.recent_roms.length > 0" class="arena-section">
          <div class="arena-section__head">
            <h2>{{ t("arena.status.recentGames") }}</h2>
          </div>
          <div class="arena-recent-grid">
            <component
              :is="user ? 'router-link' : 'div'"
              v-for="(rom, idx) in status.recent_roms"
              :key="rom.id"
              :to="
                user ? { name: ROUTES.ROM, params: { id: rom.id } } : undefined
              "
              class="arena-recent-card r-card-fade"
              :style="{ '--card-fade-i': idx }"
            >
              <div class="arena-recent-card__art">
                <img
                  v-if="rom.cover_url"
                  :src="rom.cover_url"
                  :alt="rom.name"
                  loading="lazy"
                />
                <RIcon v-else icon="mdi-gamepad-variant-outline" :size="28" />
              </div>
              <div class="arena-recent-card__name">{{ rom.name }}</div>
              <div class="arena-recent-card__plat">{{ rom.platform_name }}</div>
            </component>
          </div>
        </section>
      </template>
    </div>
  </div>
</template>

<style scoped>
.arena-status-shell {
  position: relative;
  min-height: 100dvh;
  background: transparent;
}

.arena-status-shell--default {
  background: var(--r-color-bg);
}

.arena-status-default-bg {
  position: fixed;
  inset: 0;
  z-index: 0;
  pointer-events: none;
  background-image: url("/assets/auth_background.svg");
  background-size: cover;
  background-position: center;
  filter: blur(48px) saturate(1.1);
  transform: scale(1.14);
  opacity: 0.24;
}

.arena-status-default-bg::after {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(
    to bottom,
    color-mix(in srgb, var(--r-color-bg) 35%, transparent) 0%,
    color-mix(in srgb, var(--r-color-bg) 75%, transparent) 65%,
    color-mix(in srgb, var(--r-color-bg) 94%, transparent) 100%
  );
}

.arena-status-page {
  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 1120px;
  margin: 0 auto;
  padding: 28px 20px 64px;
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.arena-status-page--with-nav {
  padding-top: calc(var(--r-nav-h) + 22px);
}

.arena-balcao-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding-bottom: 16px;
  border-bottom: 1px solid var(--r-color-border);
}

.arena-balcao-head__brand {
  display: flex;
  align-items: center;
  gap: 14px;
}

.arena-balcao-head__logo {
  width: 48px;
  height: 48px;
  object-fit: contain;
  border-radius: 10px;
}

.arena-balcao-head__title {
  margin: 0;
  font-size: 21px;
  font-weight: 800;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--r-color-fg-heading);
}

:global(html[data-arena-theme="neon"]) .arena-balcao-head__title {
  background: linear-gradient(90deg, #00ffff 0%, #c084fc 55%, #ff4fa3 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.arena-balcao-head__sub {
  margin: 2px 0 0;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--r-color-fg-muted);
}

.arena-balcao-head__ver {
  display: inline-block;
  margin-top: 2px;
  font-size: 11px;
  color: var(--r-color-fg-faint);
}

.arena-balcao-head__right {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.arena-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 12.5px;
  background: var(--r-color-surface);
  border: 1px solid var(--r-color-border);
  color: var(--r-color-fg);
}

.arena-status-pill--online {
  border-color: color-mix(in srgb, var(--r-color-success) 45%, transparent);
}

.arena-status-pill--offline {
  border-color: color-mix(in srgb, var(--r-color-danger) 50%, transparent);
  color: var(--r-color-danger-fg);
}

.arena-status-pill--accent {
  border-color: color-mix(
    in srgb,
    var(--r-color-brand-primary) 48%,
    transparent
  );
  color: var(--r-color-brand-primary);
}

.arena-login-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 16px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  text-decoration: none;
  color: var(--r-color-fg-heading);
  background: color-mix(in srgb, var(--r-color-brand-primary) 18%, transparent);
  border: 1px solid
    color-mix(in srgb, var(--r-color-brand-primary) 55%, transparent);
  transition:
    border-color 0.15s ease,
    box-shadow 0.15s ease;
}

.arena-login-btn--neon {
  background: linear-gradient(
    135deg,
    rgba(0, 229, 255, 0.16) 0%,
    rgba(139, 0, 255, 0.32) 55%,
    rgba(255, 0, 127, 0.26) 100%
  );
  border-color: rgba(0, 255, 255, 0.55);
  box-shadow: 0 0 14px rgba(0, 255, 255, 0.18);
  color: #f4f6ff;
}

.arena-login-btn:hover {
  border-color: var(--r-color-brand-primary);
}

.arena-empty-box {
  padding: 26px 20px;
  border-radius: 12px;
  border: 1px dashed var(--r-color-border-strong);
  background: color-mix(in srgb, var(--r-color-bg-elevated) 55%, transparent);
  text-align: center;
  font-size: 13.5px;
  color: var(--r-color-fg-muted);
}

.arena-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #22c55e;
  box-shadow: 0 0 8px rgba(34, 197, 94, 0.85);
}

.arena-dot--sm {
  width: 6px;
  height: 6px;
}

.arena-dot--cyan {
  width: 7px;
  height: 7px;
  background: #00e5ff;
  box-shadow: 0 0 8px rgba(0, 229, 255, 0.85);
}

.arena-dot--magenta {
  width: 7px;
  height: 7px;
  background: #ff4fa3;
  box-shadow: 0 0 8px rgba(255, 79, 163, 0.85);
}

.arena-kpi-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

@media (max-width: 760px) {
  .arena-kpi-row {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.arena-kpi-box {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px 20px;
  border-radius: 14px;
  background: var(--r-color-bg-elevated);
  border: 1px solid var(--r-color-border);
  backdrop-filter: blur(14px);
}

:global(html[data-arena-theme="neon"]) .arena-kpi-box--cyan {
  border-color: rgba(0, 255, 255, 0.24);
}

:global(html[data-arena-theme="neon"]) .arena-kpi-box--magenta {
  border-color: rgba(255, 0, 127, 0.28);
}

:global(html[data-arena-theme="neon"]) .arena-kpi-box--purple {
  border-color: rgba(139, 0, 255, 0.34);
}

.arena-kpi-box__label {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--r-color-fg-muted);
}

.arena-kpi-box__val {
  font-size: 28px;
  font-weight: 800;
  color: var(--r-color-fg-heading);
  line-height: 1.12;
}

.arena-kpi-box__sub {
  font-size: 12px;
  color: var(--r-color-fg-muted);
}

.arena-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.arena-section__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.arena-section__head h2 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 17px;
  font-weight: 700;
  color: var(--r-color-fg-heading);
}

.arena-count-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  height: 22px;
  padding: 0 7px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  background: color-mix(in srgb, var(--r-color-brand-primary) 16%, transparent);
  border: 1px solid
    color-mix(in srgb, var(--r-color-brand-primary) 42%, transparent);
  color: var(--r-color-brand-primary);
}

.arena-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 20px 22px;
  border-radius: 14px;
  background: rgba(14, 12, 26, 0.72);
  border: 1px solid rgba(0, 255, 255, 0.22);
  backdrop-filter: blur(16px);
}

.arena-panel__head h2 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
}

.arena-muted {
  margin: 0;
  font-size: 13px;
  color: #9ea4c4;
}

.arena-online-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.arena-playing-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
  gap: 14px;
}

.arena-play-card {
  position: relative;
  overflow: hidden;
  border-radius: 14px;
  padding: 14px 16px;
  background: rgba(14, 12, 26, 0.85);
  border: 1px solid rgba(34, 197, 94, 0.36);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.arena-play-card__bg {
  position: absolute;
  inset: 0;
  background-size: cover;
  background-position: center;
  opacity: 0.22;
  filter: blur(4px) saturate(1.2);
  pointer-events: none;
}

.arena-play-card__top,
.arena-play-card__body {
  position: relative;
  z-index: 1;
}

.arena-play-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.arena-play-badges {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}

.arena-play-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.08em;
  background: rgba(34, 197, 94, 0.16);
  border: 1px solid rgba(34, 197, 94, 0.45);
  color: #4ade80;
}

.arena-netplay-pill {
  display: inline-flex;
  align-items: center;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.04em;
  background: rgba(132, 204, 22, 0.16);
  border: 1px solid rgba(132, 204, 22, 0.45);
  color: #bef264;
}

.arena-play-meta {
  font-size: 11.5px;
  padding: 3px 9px;
  border-radius: 999px;
  background: rgba(8, 7, 17, 0.72);
  border: 1px solid rgba(255, 255, 255, 0.12);
  color: #cbd5e1;
}

.arena-play-card__body {
  display: flex;
  align-items: center;
  gap: 14px;
}

.arena-avatar-ring {
  width: 54px;
  height: 54px;
  border-radius: 50%;
  border: 2px solid #22c55e;
  box-shadow: 0 0 14px rgba(34, 197, 94, 0.35);
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #16142a;
  font-size: 20px;
  font-weight: 800;
  color: #00e5ff;
  flex-shrink: 0;
}

.arena-avatar-ring img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.arena-play-card__info {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.arena-play-card__user {
  font-size: 15px;
  color: #ffffff;
}

.arena-play-card__game {
  font-size: 14px;
  font-weight: 600;
  color: #00e5ff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-play-card__plat {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #cbd5e1;
}

.arena-plat-icon {
  width: 15px;
  height: 15px;
  object-fit: contain;
  filter: brightness(0) invert(1);
}

.arena-chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.arena-user-chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 13px;
  border-radius: 999px;
  font-size: 13px;
  background: rgba(14, 12, 26, 0.78);
  border: 1px solid rgba(0, 255, 255, 0.24);
  color: #f4f6ff;
}

.arena-user-chip--listening {
  border-color: rgba(255, 0, 127, 0.45);
}

.arena-user-chip__sub {
  font-size: 12.5px;
  color: #9ea4c4;
}

.arena-netplay-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
}

.arena-netplay-card {
  padding: 12px 14px;
  border-radius: 12px;
  background: rgba(14, 12, 26, 0.74);
  border: 1px solid rgba(139, 0, 255, 0.4);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.arena-netplay-card__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.arena-tabs {
  display: inline-flex;
  padding: 3px;
  border-radius: 10px;
  background: var(--r-color-surface);
  border: 1px solid var(--r-color-border);
  gap: 4px;
}

.arena-tab {
  padding: 5px 13px;
  border-radius: 7px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--r-color-fg-muted);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.arena-tab--active {
  background: color-mix(in srgb, var(--r-color-brand-primary) 18%, transparent);
  border-color: color-mix(
    in srgb,
    var(--r-color-brand-primary) 55%,
    transparent
  );
  color: var(--r-color-brand-primary);
}

.arena-tab--active.arena-tab--neon {
  background: linear-gradient(
    90deg,
    rgba(0, 255, 255, 0.2) 0%,
    rgba(255, 0, 127, 0.24) 100%
  );
  border-color: rgba(0, 255, 255, 0.55);
  box-shadow: 0 0 12px rgba(0, 255, 255, 0.24);
  color: #ffffff;
}

.arena-browse-card {
  border-radius: 14px;
  padding: 14px 16px;
  background: var(--r-color-bg-elevated);
  border: 1px solid var(--r-color-border);
  backdrop-filter: blur(14px);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.arena-browse-card--listening {
  border-color: rgba(255, 0, 127, 0.36);
}

.arena-browse-badge {
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 10px;
  font-weight: 800;
  letter-spacing: 0.08em;
  background: color-mix(in srgb, var(--r-color-brand-primary) 14%, transparent);
  border: 1px solid
    color-mix(in srgb, var(--r-color-brand-primary) 36%, transparent);
  color: var(--r-color-brand-primary);
}

.arena-browse-badge--listening {
  background: rgba(255, 0, 127, 0.16);
  border-color: rgba(255, 0, 127, 0.45);
  color: #ff7cc2;
}

.arena-avatar-ring--cyan {
  border-color: var(--r-color-brand-primary);
  background: var(--r-color-avatar-gradient);
  color: #ffffff;
  box-shadow: 0 0 14px
    color-mix(in srgb, var(--r-color-brand-primary) 35%, transparent);
}

.arena-avatar-ring--magenta {
  border-color: #ff4fa3;
  background: linear-gradient(135deg, #8b00ff, #ff007f);
  color: #ffffff;
  box-shadow: 0 0 14px rgba(255, 0, 127, 0.35);
}

.arena-rankings-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

@media (max-width: 820px) {
  .arena-rankings-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

.arena-rank-card {
  padding: 18px 20px;
  border-radius: 14px;
  background: var(--r-color-bg-elevated);
  border: 1px solid var(--r-color-border);
  backdrop-filter: blur(14px);
}

:global(html[data-arena-theme="neon"]) .arena-rank-card--cyan {
  border-color: rgba(0, 255, 255, 0.22);
}

:global(html[data-arena-theme="neon"]) .arena-rank-card--magenta {
  border-color: rgba(255, 0, 127, 0.24);
}

.arena-rank-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #9ea4c4;
  margin-bottom: 14px;
}

.arena-rank-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.arena-rank-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.arena-rank-row__top {
  display: flex;
  align-items: center;
  gap: 10px;
}

.arena-rank-badge {
  width: 28px;
  height: 24px;
  border-radius: 6px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11.5px;
  font-weight: 800;
  background: rgba(255, 255, 255, 0.08);
  color: #9ea4c4;
  flex-shrink: 0;
}

.arena-rank-badge--1 {
  background: rgba(250, 204, 21, 0.18);
  border: 1px solid rgba(250, 204, 21, 0.55);
  color: #facc15;
}

.arena-rank-badge--2 {
  background: rgba(203, 213, 225, 0.16);
  border: 1px solid rgba(203, 213, 225, 0.45);
  color: #e2e8f0;
}

.arena-rank-badge--3 {
  background: rgba(251, 146, 60, 0.16);
  border: 1px solid rgba(251, 146, 60, 0.45);
  color: #fb923c;
}

.arena-rank-row__info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.arena-rank-row__name {
  font-size: 13.5px;
  color: #f4f6ff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-rank-row__sub {
  font-size: 11.5px;
  color: #9ea4c4;
}

.arena-rank-row__val {
  font-size: 13px;
  white-space: nowrap;
}

.arena-val--cyan {
  color: var(--r-color-brand-primary);
}

.arena-val--magenta {
  color: var(--r-color-brand-secondary);
}

.arena-rank-bar {
  width: 100%;
  height: 5px;
  border-radius: 999px;
  background: var(--r-color-surface);
  overflow: hidden;
}

.arena-rank-bar__fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(
    90deg,
    var(--r-color-brand-primary) 0%,
    var(--r-color-brand-secondary) 100%
  );
}

:global(html[data-arena-theme="neon"]) .arena-rank-bar__fill {
  background: linear-gradient(90deg, #00ffff 0%, #8b00ff 55%, #ff007f 100%);
}

.arena-recent-grid {
  display: grid;
  grid-template-columns: repeat(8, minmax(0, 1fr));
  gap: 12px;
}

@media (max-width: 960px) {
  .arena-recent-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}

@media (max-width: 560px) {
  .arena-recent-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.arena-recent-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  text-decoration: none;
  color: inherit;
}

.arena-recent-card__art {
  aspect-ratio: 3 / 4;
  border-radius: 10px;
  overflow: hidden;
  background: rgba(14, 12, 26, 0.72);
  border: 1px solid rgba(0, 255, 255, 0.18);
  display: flex;
  align-items: center;
  justify-content: center;
}

.arena-recent-card__art img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.arena-recent-card__name {
  font-size: 12.5px;
  font-weight: 600;
  color: #f4f6ff;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-recent-card__plat {
  font-size: 11.5px;
  color: #9ea4c4;
}
</style>
