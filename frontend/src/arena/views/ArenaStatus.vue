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
// Keyed by URL: a visitor gets 404 once the player leaves the Lobby.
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

/** Splits off the last word, which the neon theme paints in its second color. */
function splitLastWord(text: string): { head: string; tail: string } {
  const trimmed = text.trim();
  const cut = trimmed.lastIndexOf(" ");
  if (cut < 0) return { head: trimmed, tail: "" };
  return { head: trimmed.slice(0, cut), tail: trimmed.slice(cut + 1) };
}

const brandTitle = computed(() => splitLastWord(config.value.instance_title));
const brandSub = computed(() => splitLastWord(config.value.instance_subtitle));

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
  if (mins < 1) return t("arena.status.elapsedNow");
  if (mins < 60) return t("arena.status.elapsedMinutes", { m: mins });
  return t("arena.status.elapsedHours", {
    h: Math.floor(mins / 60),
    m: mins % 60,
  });
}

function deviceLabel(device: string): string {
  const name = device.trim() || "web";
  if (name.toLowerCase() === "web") return t("arena.status.deviceWeb");
  return name.charAt(0).toUpperCase() + name.slice(1);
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
      :class="
        user ? 'arena-status-page--with-nav' : 'arena-status-page--visitor'
      "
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
              <span class="arena-balcao-head__title-head">{{
                brandTitle.head
              }}</span>
              <span
                v-if="brandTitle.tail"
                class="arena-balcao-head__title-tail"
                >{{ brandTitle.tail }}</span
              >
            </h1>
            <p v-if="config.instance_subtitle" class="arena-balcao-head__sub">
              <span class="arena-balcao-head__sub-head">{{
                brandSub.head
              }}</span>
              <template v-if="brandSub.tail">
                <span class="arena-balcao-head__sub-tail">{{
                  brandSub.tail
                }}</span>
              </template>
            </p>
            <span class="arena-balcao-head__ver"
              >v{{ config.arena_version }}</span
            >
          </div>
        </div>

        <div class="arena-balcao-head__right">
          <span
            v-if="rankings && rankings.user_total_minutes !== null && user"
            class="arena-status-pill arena-status-pill--user"
          >
            <span class="arena-dot arena-dot--magenta" />
            <span class="arena-status-pill__label">
              {{ t("arena.status.player") }}
              <strong>{{ user.username }}</strong>:
            </span>
            <span class="arena-status-pill__val">
              {{
                t("arena.status.playedTime", {
                  time: formatMinutes(rankings.user_total_minutes),
                })
              }}
            </span>
          </span>

          <span class="arena-status-pill arena-status-pill--online">
            <span class="arena-dot arena-dot--pulse" />
            <strong>{{ t("arena.status.serverOnline") }}</strong>
            <span v-if="status" class="arena-status-pill__muted">
              · {{ t("arena.status.uptime") }}
              {{ formatUptime(status.uptime_seconds) }}
            </span>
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
                  <span class="arena-play-badge">
                    <span class="arena-dot arena-dot--sm" />
                    {{ t("arena.status.playingBadge") }}
                  </span>
                  <span class="arena-play-meta">
                    {{ deviceLabel(p.device_type)
                    }}<span
                      v-if="elapsedLabel(p.started_at)"
                      class="arena-play-meta__time"
                    >
                      · {{ elapsedLabel(p.started_at) }}</span
                    >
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
                  <div
                    class="arena-play-card__info arena-play-card__info--playing"
                  >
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
                    <div
                      v-if="p.netplay"
                      class="arena-netplay-line"
                      :class="{
                        'arena-netplay-line--host': p.netplay.role === 'host',
                      }"
                      :title="`${
                        p.netplay.role === 'host'
                          ? t('arena.status.netplayHost')
                          : t('arena.status.netplayGuest')
                      } · ${p.netplay.room_name}`"
                    >
                      <RIcon
                        v-if="p.netplay.role === 'host'"
                        icon="mdi-crown"
                        :size="13"
                        class="arena-netplay-line__crown"
                      />
                      <span v-else class="arena-netplay-line__dot" />
                      <span class="arena-netplay-line__text">
                        Netplay: <strong>{{ p.netplay.room_name }}</strong>
                      </span>
                      <span
                        v-if="p.netplay.max_players > 0"
                        class="arena-netplay-line__slots"
                      >
                        {{ p.netplay.current_players }}/{{
                          p.netplay.max_players
                        }}
                      </span>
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
                  {{ t("arena.status.browsingBadge") }}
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
                    <div class="arena-play-card__sub">
                      {{ t("arena.status.activeNow") }} ·
                      {{
                        t("arena.status.browsingIn", {
                          name: config.instance_title,
                        })
                      }}
                    </div>
                  </div>
                </div>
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
                user ? { name: ROUTES.ROM, params: { rom: rom.id } } : undefined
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
              <div class="arena-recent-card__info">
                <div class="arena-recent-card__name">{{ rom.name }}</div>
                <div class="arena-recent-card__plat">
                  <img
                    v-if="rom.platform_slug && !failedIcons[rom.platform_slug]"
                    :src="`/assets/platforms/${rom.platform_slug}.svg`"
                    alt=""
                    class="arena-plat-icon"
                    @error="onIconError(rom.platform_slug)"
                  />
                  <span>{{ rom.platform_name }}</span>
                </div>
              </div>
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
  /* Lobby palette: the Balcão's colors under neon, RomM tokens elsewhere. */
  --lb-cyan: var(--arena-cyan, var(--r-color-brand-primary));
  --lb-magenta: var(--arena-magenta, var(--r-color-brand-secondary));
  --lb-purple: var(--arena-purple, var(--r-color-brand-accent));
  --lb-purple-soft: var(--arena-purple-soft, var(--r-color-brand-accent));
  --lb-green: var(--arena-green, var(--r-color-success));
  --lb-gold: var(--arena-gold, var(--r-color-warning));
  --lb-text: var(--arena-text, var(--r-color-fg));
  --lb-white: var(--r-color-fg-heading);
  --lb-muted: var(--arena-muted, var(--r-color-fg-muted));
  --lb-glass: var(--arena-lobby-glass, var(--r-color-bg-elevated));
  --lb-card: var(--arena-lobby-card, var(--r-color-bg-elevated));
  --lb-tile: var(--arena-lobby-tile, var(--r-color-surface));
  --lb-shade: var(--arena-lobby-shade, var(--r-color-canvas-bg-deep));
  --lb-black: var(--arena-black, var(--r-color-canvas-bg-deep));
  --lb-cyan-pale: var(--arena-cyan-pale, var(--r-color-brand-primary));
  --lb-cyan-light: var(--arena-cyan-light, var(--r-color-brand-primary));
  --lb-cyan-sub: var(--arena-cyan-sub, var(--r-color-fg-muted));
  --lb-pink-light: var(--arena-pink-light, var(--r-color-brand-secondary));
  --lb-pink-pale: var(--arena-pink-pale, var(--r-color-brand-secondary));
  --lb-green-light: var(--arena-green-light, var(--r-color-success));
  --lb-green-pale: var(--arena-green-pale, var(--r-color-success));
  --lb-gold-pale: var(--arena-gold-pale, var(--r-color-warning));
  --lb-slate: var(--arena-slate, var(--r-color-fg-secondary));
  --lb-slate-light: var(--arena-slate-light, var(--r-color-fg));
  --lb-slate-dim: var(--arena-slate-dim, var(--r-color-fg-muted));
  --lb-heading-dim: var(--arena-heading-dim, var(--r-color-fg-muted));
  --lb-blur: 14px;

  position: relative;
  z-index: 1;
  width: 100%;
  max-width: 1212px;
  margin: 0 auto;
  padding: 24px 16px 48px;
  font-size: 16px;
  line-height: normal;
  color: var(--lb-text);
}

.arena-status-page--with-nav {
  padding-top: 24px;
}

/* AppLayout keeps the nav bar's height free even when it hides the bar for
   visitors; pull the page back up so it starts like the signed-in one. */
.arena-status-page--visitor {
  margin-top: calc(var(--r-safe-t) - var(--r-nav-h));
}

.arena-balcao-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 24px;
  padding-bottom: 18px;
  border-bottom: 1px solid color-mix(in srgb, var(--lb-cyan) 16%, transparent);
}

.arena-balcao-head__brand {
  display: flex;
  align-items: center;
  gap: 14px;
}

.arena-balcao-head__logo {
  width: 50px;
  height: 54px;
  object-fit: contain;
  display: block;
  flex-shrink: 0;
  filter: drop-shadow(
    0 0 8px color-mix(in srgb, var(--lb-cyan) 35%, transparent)
  );
}

.arena-balcao-head__title {
  margin: 0;
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 7px;
  font-size: 23.7px;
  font-weight: 900;
  letter-spacing: 0.03em;
  line-height: 1.05;
  text-transform: uppercase;
  color: var(--r-color-fg-heading);
}

:global(html[data-arena-theme="neon"] .arena-balcao-head__title) {
  color: var(--lb-cyan);
}

:global(html[data-arena-theme="neon"] .arena-balcao-head__title-head) {
  color: var(--lb-cyan);
  text-shadow: 0 0 12px color-mix(in srgb, var(--lb-cyan) 45%, transparent);
}

:global(html[data-arena-theme="neon"] .arena-balcao-head__title-tail) {
  color: var(--lb-magenta);
  text-shadow: 0 0 12px color-mix(in srgb, var(--lb-magenta) 50%, transparent);
}

:global(html[data-arena-theme="neon"] .arena-balcao-head__sub-head) {
  color: var(--lb-cyan-sub);
}

:global(html[data-arena-theme="neon"] .arena-balcao-head__sub-tail) {
  color: var(--lb-pink-light);
}

.arena-balcao-head__sub {
  margin: 3px 0 0;
  display: flex;
  flex-wrap: wrap;
  gap: 0.35em;
  font-size: 12.5px;
  font-weight: 800;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  color: var(--lb-muted);
}

.arena-balcao-head__ver {
  display: block;
  margin-top: 3px;
  font-size: 12.2px;
  color: var(--lb-muted);
}

.arena-balcao-head__right {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
}

.arena-status-pill {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 8px 15px;
  border-radius: 999px;
  font-size: 13.8px;
  font-weight: 600;
  background: var(--lb-glass);
  backdrop-filter: blur(var(--lb-blur));
  border: 1px solid color-mix(in srgb, var(--lb-cyan) 24%, transparent);
  box-shadow: 0 4px 18px color-mix(in srgb, var(--lb-black) 35%, transparent);
  color: var(--lb-text);
}

.arena-status-pill__muted {
  color: var(--lb-muted);
  font-size: 13.1px;
  font-weight: 500;
}

.arena-status-pill__label {
  color: var(--lb-muted);
  font-size: 13.4px;
  font-weight: 500;
}

.arena-status-pill__label strong {
  color: var(--lb-white);
  font-weight: 600;
}

.arena-status-pill__val {
  color: var(--lb-cyan-light);
  font-size: 13.4px;
  font-weight: 700;
}

.arena-status-pill--online {
  border-color: color-mix(in srgb, var(--lb-cyan) 24%, transparent);
}

.arena-status-pill--offline {
  border-color: color-mix(in srgb, var(--r-color-danger) 50%, transparent);
  color: var(--r-color-danger-fg);
}

.arena-status-pill--accent {
  border-color: color-mix(in srgb, var(--lb-cyan) 48%, transparent);
  color: var(--lb-cyan);
}

.arena-status-pill--user {
  gap: 7px;
  border-color: color-mix(in srgb, var(--lb-magenta) 32%, transparent);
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
  padding: 28px;
  border-radius: 15px;
  border: 1px dashed color-mix(in srgb, var(--lb-cyan) 26%, transparent);
  background: var(--lb-glass);
  backdrop-filter: blur(var(--lb-blur));
  text-align: center;
  color: var(--lb-muted);
}

.arena-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
  background: var(--lb-green);
  box-shadow: 0 0 8px color-mix(in srgb, var(--lb-green) 70%, transparent);
}

.arena-dot--pulse {
  animation: arena-dot-pulse 2.2s infinite;
}

@keyframes arena-dot-pulse {
  0% {
    box-shadow: 0 0 0 0 color-mix(in srgb, var(--lb-green) 60%, transparent);
  }
  70% {
    box-shadow: 0 0 0 8px color-mix(in srgb, var(--lb-green) 0%, transparent);
  }
  100% {
    box-shadow: 0 0 0 0 color-mix(in srgb, var(--lb-green) 0%, transparent);
  }
}

.arena-dot--sm {
  width: 6px;
  height: 6px;
}

.arena-dot--cyan {
  background: var(--lb-cyan);
  box-shadow: 0 0 8px color-mix(in srgb, var(--lb-cyan) 70%, transparent);
}

.arena-dot--magenta {
  background: var(--lb-magenta);
  box-shadow: 0 0 8px color-mix(in srgb, var(--lb-magenta) 65%, transparent);
}

.arena-kpi-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 14px;
  margin-bottom: 28px;
}

.arena-kpi-box {
  display: flex;
  flex-direction: column;
  padding: 16px 18px;
  border-radius: 15px;
  background: var(--lb-glass);
  backdrop-filter: blur(var(--lb-blur));
  border: 1px solid color-mix(in srgb, var(--lb-cyan) 34%, transparent);
  box-shadow:
    0 8px 26px color-mix(in srgb, var(--lb-black) 32%, transparent),
    0 0 14px color-mix(in srgb, var(--lb-cyan) 8%, transparent);
}

:global(html[data-arena-theme="neon"] .arena-kpi-box--cyan) {
  border-color: color-mix(in srgb, var(--lb-cyan) 34%, transparent);
}

:global(html[data-arena-theme="neon"] .arena-kpi-box--magenta) {
  border-color: color-mix(in srgb, var(--lb-magenta) 38%, transparent);
  box-shadow:
    0 8px 26px color-mix(in srgb, var(--lb-black) 32%, transparent),
    0 0 14px color-mix(in srgb, var(--lb-magenta) 9%, transparent);
}

:global(html[data-arena-theme="neon"] .arena-kpi-box--purple) {
  border-color: color-mix(in srgb, var(--lb-purple-soft) 42%, transparent);
  box-shadow:
    0 8px 26px color-mix(in srgb, var(--lb-black) 32%, transparent),
    0 0 14px color-mix(in srgb, var(--lb-purple) 11%, transparent);
}

.arena-kpi-box__label {
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--lb-muted);
}

.arena-kpi-box__val {
  margin-top: 6px;
  font-size: 28.8px;
  font-weight: 800;
  line-height: 1.2;
  color: var(--lb-white);
}

.arena-kpi-box__sub {
  margin-top: 4px;
  font-size: 12.8px;
  color: var(--lb-muted);
}

/* Block, not flex: margins then collapse like the Balcão's sections. */
.arena-section {
  display: block;
}

.arena-section__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 26px 0 14px;
}

.arena-section__head h2 {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 17.9px;
  font-weight: 700;
  color: var(--lb-text);
}

.arena-count-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 700;
  background: color-mix(in srgb, var(--lb-cyan) 14%, transparent);
  border: 1px solid color-mix(in srgb, var(--lb-cyan) 35%, transparent);
  color: var(--lb-cyan-pale);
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
  font-size: 13.8px;
  color: var(--lb-muted);
}

/* One grid for everyone online: playing cards first, then listening and
   browsing, filling a row before starting the next. */
.arena-online-stack {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
  gap: 16px;
}

.arena-playing-grid {
  display: contents;
}

.arena-play-card {
  position: relative;
  overflow: hidden;
  border-radius: 16px;
  padding: 16px;
  background: var(--lb-card);
  border: 1px solid color-mix(in srgb, var(--lb-green) 45%, transparent);
  box-shadow:
    0 8px 24px color-mix(in srgb, var(--lb-black) 35%, transparent),
    0 0 14px color-mix(in srgb, var(--lb-green) 10%, transparent);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* Darkens the cover from the left so the text stays readable. */
.arena-play-card::after {
  content: "";
  position: absolute;
  inset: 0;
  background: linear-gradient(
    95deg,
    color-mix(in srgb, var(--lb-shade) 86%, transparent) 0%,
    color-mix(in srgb, var(--lb-shade) 56%, transparent) 55%,
    color-mix(in srgb, var(--lb-shade) 24%, transparent) 100%
  );
  pointer-events: none;
}

.arena-play-card__bg {
  position: absolute;
  inset: 0;
  background-size: cover;
  background-position: center;
  opacity: 0.52;
  filter: blur(1px) brightness(0.8);
  transform: scale(1.05);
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

.arena-play-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  width: fit-content;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 11.2px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  background: color-mix(in srgb, var(--lb-green) 20%, transparent);
  border: 1px solid color-mix(in srgb, var(--lb-green) 48%, transparent);
  color: var(--lb-green-pale);
}

.arena-netplay-line {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  gap: 5px;
  max-width: 100%;
  margin-top: 4px;
  padding: 1px 8px;
  border-radius: 999px;
  font-size: 11.2px;
  line-height: 1.3;
  background: color-mix(in srgb, var(--lb-cyan) 14%, transparent);
  border: 1px solid color-mix(in srgb, var(--lb-cyan) 38%, transparent);
  color: var(--lb-cyan-pale);
}

.arena-netplay-line--host {
  background: color-mix(in srgb, var(--lb-gold) 14%, transparent);
  border-color: color-mix(in srgb, var(--lb-gold) 45%, transparent);
  color: var(--lb-gold-pale);
}

.arena-netplay-line strong {
  font-weight: 700;
  color: var(--lb-white);
}

.arena-netplay-line__text {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-netplay-line__crown {
  flex-shrink: 0;
  color: var(--lb-gold);
  filter: drop-shadow(
    0 0 4px color-mix(in srgb, var(--lb-gold) 55%, transparent)
  );
}

.arena-netplay-line__dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  flex-shrink: 0;
  background: var(--lb-cyan);
  box-shadow: 0 0 6px var(--lb-cyan);
}

.arena-netplay-line__slots {
  flex-shrink: 0;
  margin-left: 2px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  opacity: 0.92;
}

.arena-play-meta {
  flex-shrink: 0;
  white-space: nowrap;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 11.2px;
  font-weight: 600;
  background: color-mix(in srgb, var(--lb-shade) 72%, transparent);
  border: 1px solid color-mix(in srgb, var(--lb-white) 14%, transparent);
  color: var(--lb-slate-light);
}

.arena-play-meta__time {
  font-weight: 400;
  color: var(--lb-slate-dim);
}

.arena-play-card__body {
  display: flex;
  align-items: center;
  gap: 14px;
}

.arena-avatar-ring {
  width: 80px;
  height: 80px;
  border-radius: 50%;
  border: 2px solid color-mix(in srgb, var(--lb-green) 60%, transparent);
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--r-color-avatar-gradient);
  font-size: 25.6px;
  font-weight: 800;
  color: var(--lb-white);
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
}

.arena-play-card__info--playing {
  min-height: 84px;
  justify-content: center;
}

.arena-play-card__user {
  font-weight: 700;
  font-size: 15.4px;
  color: var(--lb-white);
  text-shadow: 0 1px 2px color-mix(in srgb, var(--lb-black) 60%, transparent);
}

.arena-play-card__game {
  margin-top: 2px;
  font-size: 14.4px;
  font-weight: 600;
  color: var(--lb-green-light);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  text-shadow: 0 1px 2px color-mix(in srgb, var(--lb-black) 60%, transparent);
}

.arena-play-card__plat {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  margin-top: 3px;
  font-size: 12.5px;
  color: var(--lb-slate);
}

.arena-play-card__plat span {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-play-card__sub {
  margin-top: 3px;
  font-size: 12.8px;
  color: var(--lb-muted);
}

.arena-plat-icon {
  width: 16px;
  height: 16px;
  object-fit: contain;
  flex-shrink: 0;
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

.arena-tabs {
  display: inline-flex;
  gap: 4px;
  padding: 4px;
  border-radius: 11px;
  background: var(--lb-glass);
  backdrop-filter: blur(var(--lb-blur));
  border: 1px solid color-mix(in srgb, var(--lb-white) 12%, transparent);
}

.arena-tab {
  padding: 6px 14px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--lb-muted);
  font-size: 13.1px;
  font-weight: 600;
  cursor: pointer;
  transition:
    color 0.15s ease,
    background 0.15s ease,
    border-color 0.15s ease;
}

.arena-tab:hover {
  color: var(--lb-white);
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
    color-mix(in srgb, var(--lb-cyan) 22%, transparent),
    color-mix(in srgb, var(--lb-magenta) 24%, transparent)
  );
  border-color: color-mix(in srgb, var(--lb-cyan) 45%, transparent);
  box-shadow: 0 0 12px color-mix(in srgb, var(--lb-cyan) 18%, transparent);
  color: var(--lb-white);
}

.arena-browse-card {
  border-radius: 16px;
  padding: 16px;
  background: var(--lb-glass);
  backdrop-filter: blur(var(--lb-blur));
  border: 1px solid color-mix(in srgb, var(--lb-cyan) 34%, transparent);
  box-shadow:
    0 8px 24px color-mix(in srgb, var(--lb-black) 32%, transparent),
    0 0 14px color-mix(in srgb, var(--lb-cyan) 8%, transparent);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 14px;
}

.arena-browse-card--listening {
  background: var(--lb-card);
  border-color: color-mix(in srgb, var(--lb-magenta) 44%, transparent);
}

.arena-browse-badge {
  align-self: flex-start;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 11.2px;
  font-weight: 700;
  letter-spacing: 0.05em;
  background: color-mix(in srgb, var(--lb-cyan) 12%, transparent);
  border: 1px solid color-mix(in srgb, var(--lb-cyan) 38%, transparent);
  color: var(--lb-cyan-pale);
}

.arena-browse-badge--listening {
  background: color-mix(in srgb, var(--lb-magenta) 22%, transparent);
  border-color: color-mix(in srgb, var(--lb-magenta) 50%, transparent);
  color: var(--lb-pink-pale);
}

.arena-avatar-ring--cyan {
  border-color: color-mix(in srgb, var(--lb-cyan) 42%, transparent);
  background: var(--r-color-avatar-gradient);
  color: var(--lb-white);
}

.arena-avatar-ring--magenta {
  border-color: color-mix(in srgb, var(--lb-magenta) 58%, transparent);
  background: color-mix(in srgb, var(--lb-purple) 35%, transparent);
  color: var(--lb-white);
}

.arena-rankings-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 360px), 1fr));
  gap: 16px;
  margin-bottom: 26px;
}

.arena-rank-card {
  min-width: 0;
  padding: 18px;
  border-radius: 16px;
  background: var(--lb-glass);
  backdrop-filter: blur(var(--lb-blur));
  border: 1px solid color-mix(in srgb, var(--lb-cyan) 22%, transparent);
  box-shadow: 0 10px 28px color-mix(in srgb, var(--lb-black) 34%, transparent);
  overflow: hidden;
}

:global(html[data-arena-theme="neon"] .arena-rank-card--cyan) {
  border-color: color-mix(in srgb, var(--lb-cyan) 22%, transparent);
}

:global(html[data-arena-theme="neon"] .arena-rank-card--magenta) {
  border-color: color-mix(in srgb, var(--lb-magenta) 24%, transparent);
}

.arena-rank-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 14px;
  font-size: 13.1px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: var(--lb-heading-dim);
}

.arena-rank-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 11px;
}

.arena-rank-row {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.arena-rank-row__top {
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 14.4px;
}

.arena-rank-badge {
  width: 25px;
  height: 25px;
  border-radius: 7px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11.8px;
  font-weight: 700;
  background: color-mix(in srgb, var(--lb-white) 6%, transparent);
  color: var(--lb-muted);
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
  font-weight: 600;
  color: var(--lb-text);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-rank-row__sub {
  font-size: 11.8px;
  color: var(--lb-muted);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-rank-row__val {
  margin-left: auto;
  font-size: 13.8px;
  font-weight: 700;
  white-space: nowrap;
  flex-shrink: 0;
}

.arena-val--cyan {
  color: var(--lb-cyan-light);
}

.arena-val--magenta {
  color: var(--lb-pink-light);
}

.arena-rank-bar {
  width: 100%;
  height: 6px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--lb-white) 7%, transparent);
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

:global(html[data-arena-theme="neon"] .arena-rank-bar__fill) {
  background: linear-gradient(
    90deg,
    var(--lb-magenta) 0%,
    var(--lb-purple) 52%,
    var(--lb-cyan) 100%
  );
  box-shadow: 0 0 8px color-mix(in srgb, var(--lb-cyan) 35%, transparent);
}

.arena-recent-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(150px, 1fr));
  gap: 14px;
}

.arena-recent-card {
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border-radius: 13px;
  background: var(--lb-tile);
  border: 1px solid color-mix(in srgb, var(--lb-white) 10%, transparent);
  text-decoration: none;
  color: inherit;
  transition:
    transform 0.15s ease,
    border-color 0.15s ease,
    box-shadow 0.15s ease;
}

a.arena-recent-card:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--lb-cyan) 45%, transparent);
  box-shadow:
    0 8px 20px color-mix(in srgb, var(--lb-black) 40%, transparent),
    0 0 12px color-mix(in srgb, var(--lb-cyan) 14%, transparent);
}

.arena-recent-card__art {
  aspect-ratio: 3 / 4;
  overflow: hidden;
  background: var(--lb-shade);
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
  font-size: 13.6px;
  font-weight: 600;
  line-height: 1.25;
  color: var(--lb-text);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.arena-recent-card__info {
  padding: 10px;
}

.arena-recent-card__plat {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  margin-top: 5px;
  font-size: 11.8px;
  color: var(--lb-muted);
}

.arena-recent-card__plat span {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
