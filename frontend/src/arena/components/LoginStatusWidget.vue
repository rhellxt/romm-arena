<script setup lang="ts">
import { storeToRefs } from "pinia";
import { computed, onBeforeUnmount, onMounted, ref } from "vue";
import { useI18n } from "vue-i18n";
import { useArenaStore } from "@/arena/store";
import { RIcon } from "@/lib";
import { ROUTES } from "@/plugins/routeNames";

interface StatusSummary {
  online: boolean;
  uptime_seconds: number;
  kpis: {
    roms: number;
    platforms: number;
    saves: number;
    states: number;
    users: number;
    library_size_bytes: number;
  };
  players_playing: Array<{
    username: string;
    rom_name: string;
    platform_slug: string;
  }>;
  players_listening: Array<{
    username: string;
    track_title: string;
  }>;
  players_browsing: Array<{ username: string }>;
}

const { t } = useI18n();
const arenaStore = useArenaStore();
const { config } = storeToRefs(arenaStore);

const status = ref<StatusSummary | null>(null);
const failedIcons = ref<Record<string, boolean>>({});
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

const playingCount = computed(() => status.value?.players_playing.length ?? 0);
const browsingCount = computed(
  () =>
    (status.value?.players_browsing.length ?? 0) +
    (status.value?.players_listening.length ?? 0),
);
const totalOnline = computed(() => playingCount.value + browsingCount.value);

async function fetchStatus(): Promise<void> {
  if (!config.value.public_status_enabled) return;
  try {
    const resp = await fetch("/api/arena/status", { credentials: "include" });
    if (!resp.ok) return;
    status.value = (await resp.json()) as StatusSummary;
  } catch {
    // Ignore transient errors on login mini-widget.
  }
}

function onIconError(slug: string): void {
  failedIcons.value[slug] = true;
}

onMounted(() => {
  void fetchStatus();
  pollTimer = window.setInterval(() => {
    void fetchStatus();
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
  <div v-if="config.public_status_enabled && status" class="arena-lw">
    <div class="arena-lw__topbar">
      <div class="arena-lw__status">
        <span class="arena-lw__dot" />
        <strong>{{ t("arena.status.serverOnline") }}</strong>
        <span class="arena-lw__muted">
          · {{ t("arena.status.uptime") }}
          {{ formatUptime(status.uptime_seconds) }}
        </span>
      </div>
      <router-link :to="{ name: ROUTES.ARENA_STATUS }" class="arena-lw__link">
        {{ t("arena.status.fullDashboard") }} ↗
      </router-link>
    </div>

    <div class="arena-lw__kpis">
      <div class="arena-lw__card arena-lw__card--cyan">
        <span class="arena-lw__card-label">
          {{ t("arena.status.onlinePlayersUpper") }}
        </span>
        <strong class="arena-lw__card-val">{{ totalOnline }}</strong>
        <span class="arena-lw__card-sub">
          {{ t("arena.status.playing") }}: {{ playingCount }} ·
          {{ t("arena.status.libraryShort") }}: {{ browsingCount }}
        </span>
      </div>

      <div class="arena-lw__card arena-lw__card--magenta">
        <span class="arena-lw__card-label">
          {{ t("arena.status.gamesUpper") }}
        </span>
        <strong class="arena-lw__card-val">{{ status.kpis.roms }}</strong>
        <span class="arena-lw__card-sub">
          {{ t("arena.status.saves") }}: {{ status.kpis.saves }} ·
          {{ t("arena.status.statesShort") }}: {{ status.kpis.states }}
        </span>
      </div>

      <div class="arena-lw__card arena-lw__card--cyan">
        <span class="arena-lw__card-label">
          {{ t("arena.status.platformsUpper") }}
        </span>
        <strong class="arena-lw__card-val">{{ status.kpis.platforms }}</strong>
        <span class="arena-lw__card-sub">
          {{ t("arena.status.catalogedSystems") }}
        </span>
      </div>

      <div class="arena-lw__card arena-lw__card--purple">
        <span class="arena-lw__card-label">
          {{ t("arena.status.libraryUpper") }}
        </span>
        <strong class="arena-lw__card-val">
          {{ formatBytes(status.kpis.library_size_bytes) }}
        </strong>
        <span class="arena-lw__card-sub">
          {{ t("arena.status.diskSpace") }}
        </span>
      </div>
    </div>

    <div v-if="totalOnline > 0" class="arena-lw__chips">
      <span
        v-for="p in status.players_playing"
        :key="`p-${p.username}`"
        class="arena-lw__chip arena-lw__chip--playing"
      >
        <span class="arena-lw__chip-dot arena-lw__chip-dot--green" />
        <strong>{{ p.username }}</strong>
        <img
          v-if="p.platform_slug && !failedIcons[p.platform_slug]"
          :src="`/assets/platforms/${p.platform_slug}.svg`"
          :alt="p.platform_slug"
          class="arena-lw__plat"
          @error="onIconError(p.platform_slug)"
        />
        <RIcon v-else icon="mdi-gamepad-variant" :size="14" />
        <span class="arena-lw__chip-meta">{{ p.rom_name }}</span>
      </span>

      <span
        v-for="l in status.players_listening"
        :key="`l-${l.username}`"
        class="arena-lw__chip arena-lw__chip--listening"
      >
        <span class="arena-lw__chip-dot arena-lw__chip-dot--magenta" />
        <strong>{{ l.username }}</strong>
        <RIcon icon="mdi-music-note" :size="14" class="arena-lw__music" />
        <span v-if="l.track_title" class="arena-lw__chip-meta">
          {{ l.track_title }}
        </span>
      </span>

      <span
        v-for="b in status.players_browsing"
        :key="`b-${b.username}`"
        class="arena-lw__chip"
      >
        <span class="arena-lw__chip-dot arena-lw__chip-dot--cyan" />
        <strong>{{ b.username }}</strong>
        <span class="arena-lw__chip-meta">
          · {{ t("arena.status.inLibrary") }}
        </span>
      </span>
    </div>
    <p v-else class="arena-lw__empty">
      {{ t("arena.status.noOneOnline") }}
    </p>
  </div>
</template>

<style scoped>
.arena-lw {
  position: relative;
  z-index: 2;
  width: min(940px, 100%);
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 24px;
}

.arena-lw__topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 13px;
  color: #f4f6ff;
  padding: 0 2px;
}

.arena-lw__status {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.arena-lw__dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #22c55e;
  box-shadow: 0 0 10px rgba(34, 197, 94, 0.9);
}

.arena-lw__muted {
  color: #9ea4c4;
}

.arena-lw__link {
  color: #00e5ff;
  font-weight: 600;
  text-decoration: none;
}

.arena-lw__link:hover {
  text-decoration: underline;
}

.arena-lw__kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
}

@media (max-width: 720px) {
  .arena-lw__kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.arena-lw__card {
  display: flex;
  flex-direction: column;
  gap: 5px;
  padding: 15px 18px;
  border-radius: 13px;
  background: rgba(14, 12, 26, 0.72);
  border: 1px solid rgba(0, 255, 255, 0.22);
  backdrop-filter: blur(12px);
}

.arena-lw__card--magenta {
  border-color: rgba(255, 0, 127, 0.28);
}

.arena-lw__card--purple {
  border-color: rgba(139, 0, 255, 0.34);
}

.arena-lw__card-label {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #9ea4c4;
}

.arena-lw__card-val {
  font-size: 25px;
  font-weight: 800;
  color: #ffffff;
  line-height: 1.12;
}

.arena-lw__card-sub {
  font-size: 12px;
  color: #9ea4c4;
}

.arena-lw__empty {
  margin: 0;
  font-size: 12.5px;
  color: #9ea4c4;
  padding-left: 2px;
}

.arena-lw__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.arena-lw__chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 12.5px;
  background: rgba(14, 12, 26, 0.78);
  border: 1px solid rgba(0, 255, 255, 0.24);
  color: #f4f6ff;
  backdrop-filter: blur(10px);
}

.arena-lw__chip--playing {
  border-color: rgba(34, 197, 94, 0.38);
}

.arena-lw__chip--listening {
  border-color: rgba(255, 0, 127, 0.42);
}

.arena-lw__chip-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.arena-lw__chip-dot--green {
  background: #22c55e;
  box-shadow: 0 0 8px rgba(34, 197, 94, 0.85);
}

.arena-lw__chip-dot--cyan {
  background: #00e5ff;
  box-shadow: 0 0 8px rgba(0, 229, 255, 0.85);
}

.arena-lw__chip-dot--magenta {
  background: #ff4fa3;
  box-shadow: 0 0 8px rgba(255, 79, 163, 0.85);
}

.arena-lw__chip-meta {
  color: #cbd5e1;
}

.arena-lw__plat {
  width: 15px;
  height: 15px;
  object-fit: contain;
  filter: brightness(0) invert(1);
}

.arena-lw__music {
  color: #ff4fa3;
}

/* Phones: a compact strip, so the sign-in card stays close to the fold. */
html[data-bp~="xs"] .arena-lw {
  gap: 8px;
  margin-bottom: 4px;
}

html[data-bp~="xs"] .arena-lw__topbar {
  flex-wrap: wrap;
  gap: 4px 10px;
  font-size: 11.5px;
}

html[data-bp~="xs"] .arena-lw__kpis {
  gap: 6px;
}

html[data-bp~="xs"] .arena-lw__card {
  gap: 1px;
  padding: 6px 10px;
  border-radius: 10px;
}

html[data-bp~="xs"] .arena-lw__card-label {
  font-size: 9px;
}

html[data-bp~="xs"] .arena-lw__card-val {
  font-size: 16px;
}

/* The chips below already say who is playing. */
html[data-bp~="xs"] .arena-lw__card-sub {
  display: none;
}

html[data-bp~="xs"] .arena-lw__chips {
  gap: 6px;
}

html[data-bp~="xs"] .arena-lw__chip {
  padding: 3px 9px;
  font-size: 11px;
}

html[data-bp~="xs"] .arena-lw__empty {
  font-size: 11px;
}
</style>

<style>
/* Unscoped: with the status strip shown the auth column starts at the top,
   like the Balcão; without it AuthLayout keeps the card centred. The `html`
   prefix outweighs AuthLayout's scoped rule, which loads later. */
html .r-auth:has(.arena-lw) {
  place-items: start center;
}

/* Phones: AuthLayout sizes its stage for the card alone, so the strip above
   it pushed the column past the stage and under the language bar. Let the
   page grow and scroll as a whole (the browser's pull-to-refresh only works
   on the page scroll) and shrink the card to fit. */
html[data-bp~="xs"] .r-auth:has(.arena-lw) {
  height: auto;
}

html[data-bp~="xs"] .r-auth:has(.arena-lw) .r-auth__stage {
  flex: 1 0 auto;
  align-items: flex-start;
}

html[data-bp~="xs"] .r-auth:has(.arena-lw) .auth-card__inner {
  padding: var(--r-space-4) var(--r-space-4) var(--r-space-3);
  gap: var(--r-space-2);
}

html[data-bp~="xs"] .r-auth:has(.arena-lw) .auth-card__logo {
  width: 56px !important;
}

html[data-bp~="xs"] .r-auth:has(.arena-lw) .auth-card__title {
  font-size: 17px;
}

html[data-bp~="xs"] .r-auth:has(.arena-lw) .r-login__panel {
  gap: var(--r-space-2);
}
</style>
