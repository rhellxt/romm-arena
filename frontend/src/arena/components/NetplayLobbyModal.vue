<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import NetplayIcon from "@/arena/components/NetplayIcon.vue";
import {
  type NetplayLobbyRoom,
  useNetplayLobbyStore,
} from "@/arena/netplayLobbyStore";
import { useArenaStore } from "@/arena/store";

const { t } = useI18n();
const lobby = useNetplayLobbyStore();
const arena = useArenaStore();

const passwordPromptId = ref<string | null>(null);
const passwordInput = ref("");
let pollTimer: number | null = null;

function startPoll() {
  stopPoll();
  pollTimer = window.setInterval(() => {
    if (lobby.modalOpen) void lobby.fetchRooms();
  }, 6000);
}

function stopPoll() {
  if (pollTimer !== null) {
    window.clearInterval(pollTimer);
    pollTimer = null;
  }
}

watch(
  () => lobby.modalOpen,
  (open) => {
    if (open) {
      passwordPromptId.value = null;
      passwordInput.value = "";
      startPoll();
    } else {
      stopPoll();
    }
  },
);

onBeforeUnmount(() => {
  stopPoll();
});

function handleJoinClick(room: NetplayLobbyRoom) {
  if (room.current >= room.max) return;
  if (room.has_password) {
    if (passwordPromptId.value === room.session_id) {
      lobby.joinRoom(room, passwordInput.value);
      passwordPromptId.value = null;
      passwordInput.value = "";
    } else {
      passwordPromptId.value = room.session_id;
      passwordInput.value = "";
    }
    return;
  }
  lobby.joinRoom(room, "");
}

function cancelPassword() {
  passwordPromptId.value = null;
  passwordInput.value = "";
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === "Escape" && lobby.modalOpen) {
    lobby.closeModal();
  }
}

watch(
  () => lobby.modalOpen,
  (open) => {
    if (open) {
      window.addEventListener("keydown", onKeydown);
    } else {
      window.removeEventListener("keydown", onKeydown);
    }
  },
);

onBeforeUnmount(() => {
  window.removeEventListener("keydown", onKeydown);
});
</script>

<template>
  <Teleport to="body">
    <div
      v-if="lobby.modalOpen"
      class="arena-npl-backdrop"
      :class="{ 'arena-npl-backdrop--neon': arena.config.theme === 'neon' }"
      role="dialog"
      aria-modal="true"
      :aria-label="t('arena.netplay.title')"
      @click.self="lobby.closeModal()"
    >
      <div class="arena-npl-modal">
        <header class="arena-npl-head">
          <div class="arena-npl-title-wrap">
            <NetplayIcon :size="22" class="arena-npl-icon" />
            <h2 class="arena-npl-title">{{ t("arena.netplay.title") }}</h2>
          </div>
          <div class="arena-npl-actions">
            <button
              type="button"
              class="arena-npl-btn arena-npl-btn--ghost"
              :disabled="lobby.loading"
              @click="lobby.fetchRooms()"
            >
              {{ t("arena.netplay.refresh") }}
            </button>
            <button
              type="button"
              class="arena-npl-btn arena-npl-btn--ghost"
              @click="lobby.closeModal()"
            >
              {{ t("arena.netplay.close") }}
            </button>
          </div>
        </header>

        <div class="arena-npl-body">
          <div v-if="lobby.loading && !lobby.rooms.length" class="arena-npl-empty">
            {{ t("arena.netplay.loading") }}
          </div>
          <div v-else-if="lobby.error" class="arena-npl-empty arena-npl-empty--error">
            {{ t("arena.netplay.errorLoad") }}
          </div>
          <div v-else-if="!lobby.rooms.length" class="arena-npl-empty">
            <div class="arena-npl-empty-title">
              {{ t("arena.netplay.emptyTitle") }}
            </div>
            <p class="arena-npl-empty-hint">
              {{ t("arena.netplay.emptyHint") }}
            </p>
          </div>

          <div v-else class="arena-npl-list">
            <article
              v-for="room in lobby.rooms"
              :key="room.session_id"
              class="arena-npl-card"
            >
              <div class="arena-npl-card-main">
                <div class="arena-npl-cover">
                  <img
                    v-if="room.cover_url"
                    :src="room.cover_url"
                    :alt="room.rom_name"
                    loading="lazy"
                  />
                  <span v-else class="arena-npl-cover-fallback">
                    <NetplayIcon :size="24" />
                  </span>
                </div>

                <div class="arena-npl-info">
                  <div class="arena-npl-rom">
                    <span>{{ room.rom_name || room.room_name }}</span>
                    <span
                      v-if="room.has_password"
                      class="arena-npl-lock"
                      :title="t('arena.netplay.passwordPlaceholder')"
                    >
                      🔒
                    </span>
                  </div>
                  <div class="arena-npl-meta">
                    <span v-if="room.platform_name" class="arena-npl-chip">
                      {{ room.platform_name }}
                    </span>
                    <span class="arena-npl-room-name">{{ room.room_name }}</span>
                  </div>
                  <div class="arena-npl-meta-sub">
                    <span>{{ t("arena.netplay.host") }}: <strong>{{ room.host_name }}</strong></span>
                    <span class="arena-npl-dot">·</span>
                    <span>
                      {{
                        t("arena.netplay.players", {
                          current: room.current,
                          max: room.max,
                        })
                      }}
                    </span>
                  </div>
                </div>

                <div class="arena-npl-join-wrap">
                  <button
                    type="button"
                    class="arena-npl-btn arena-npl-btn--primary"
                    :disabled="room.current >= room.max"
                    @click="handleJoinClick(room)"
                  >
                    {{
                      room.current >= room.max
                        ? t("arena.netplay.full")
                        : t("arena.netplay.join")
                    }}
                  </button>
                </div>
              </div>

              <form
                v-if="passwordPromptId === room.session_id"
                class="arena-npl-pw-row"
                @submit.prevent="handleJoinClick(room)"
              >
                <input
                  v-model="passwordInput"
                  type="password"
                  class="arena-npl-pw-input"
                  :placeholder="t('arena.netplay.passwordPlaceholder')"
                  autofocus
                />
                <button
                  type="submit"
                  class="arena-npl-btn arena-npl-btn--primary"
                >
                  {{ t("arena.netplay.confirmJoin") }}
                </button>
                <button
                  type="button"
                  class="arena-npl-btn arena-npl-btn--ghost"
                  @click="cancelPassword"
                >
                  {{ t("arena.netplay.cancel") }}
                </button>
              </form>
            </article>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.arena-npl-backdrop {
  position: fixed;
  inset: 0;
  z-index: 2600;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 16px;
  background: rgba(6, 7, 14, 0.78);
  backdrop-filter: blur(12px);
  font-family: Inter, system-ui, -apple-system, sans-serif;
}

.arena-npl-modal {
  width: min(620px, 94vw);
  max-height: 84vh;
  display: flex;
  flex-direction: column;
  border-radius: 16px;
  background: var(--r-color-surface, #131622);
  border: 1px solid rgba(255, 255, 255, 0.12);
  color: var(--r-color-on-surface, #eef2ff);
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.6);
  overflow: hidden;
}

.arena-npl-backdrop--neon .arena-npl-modal {
  background: #131622;
  border-color: rgba(0, 255, 255, 0.25);
  box-shadow: 0 24px 64px rgba(0, 0, 0, 0.6);
}

.arena-npl-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
}

.arena-npl-title-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.arena-npl-icon {
  color: #f8fafc;
  flex-shrink: 0;
}

.arena-npl-title {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
}

.arena-npl-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.arena-npl-body {
  padding: 16px 20px 20px;
  overflow-y: auto;
  flex: 1 1 auto;
}

.arena-npl-empty {
  text-align: center;
  padding: 32px 12px;
  color: #94a3b8;
  font-size: 14px;
}

.arena-npl-empty--error {
  color: #fca5a5;
}

.arena-npl-empty-title {
  font-size: 14px;
  font-weight: 400;
  margin-bottom: 4px;
}

.arena-npl-empty-hint {
  margin: 0;
  font-size: 12px;
  opacity: 0.75;
}

.arena-npl-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.arena-npl-card {
  border-radius: 12px;
  padding: 12px 14px;
  background: rgba(255, 255, 255, 0.04);
  border: 1px solid rgba(255, 255, 255, 0.09);
  transition: border-color 0.15s ease, background 0.15s ease;
}

.arena-npl-card:hover {
  border-color: rgba(132, 204, 22, 0.45);
  background: rgba(255, 255, 255, 0.06);
}

.arena-npl-card-main {
  display: flex;
  align-items: center;
  gap: 12px;
}

.arena-npl-cover {
  width: 48px;
  height: 60px;
  border-radius: 8px;
  overflow: hidden;
  background: rgba(0, 0, 0, 0.35);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.arena-npl-cover img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.arena-npl-cover-fallback {
  opacity: 0.65;
}

.arena-npl-info {
  flex: 1 1 auto;
  min-width: 0;
}

.arena-npl-rom {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 700;
  font-size: 0.95rem;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-npl-lock {
  font-size: 0.85rem;
}

.arena-npl-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 3px;
  font-size: 0.78rem;
  flex-wrap: wrap;
}

.arena-npl-chip {
  padding: 1px 7px;
  border-radius: 999px;
  background: rgba(0, 240, 255, 0.12);
  border: 1px solid rgba(0, 240, 255, 0.25);
  color: #7dd3fc;
  font-weight: 600;
}

.arena-npl-room-name {
  opacity: 0.85;
}

.arena-npl-meta-sub {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
  font-size: 0.78rem;
  opacity: 0.75;
}

.arena-npl-dot {
  opacity: 0.5;
}

.arena-npl-join-wrap {
  flex-shrink: 0;
}

.arena-npl-pw-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid rgba(255, 255, 255, 0.08);
}

.arena-npl-pw-input {
  flex: 1 1 auto;
  min-width: 0;
  padding: 7px 10px;
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  background: rgba(0, 0, 0, 0.35);
  color: inherit;
  font-size: 0.85rem;
  outline: none;
}

.arena-npl-pw-input:focus {
  border-color: #84cc16;
}

.arena-npl-btn {
  border-radius: 9px;
  padding: 8px 14px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  border: 1px solid transparent;
  transition: opacity 0.15s ease, transform 0.1s ease, background 0.15s ease;
}

.arena-npl-btn:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.arena-npl-btn--primary {
  background: linear-gradient(135deg, #22c55e, #06b6d4);
  color: #06131a;
}

.arena-npl-btn--primary:hover:not(:disabled) {
  filter: brightness(1.08);
}

.arena-npl-btn--ghost {
  background: rgba(255, 255, 255, 0.07);
  border-color: rgba(255, 255, 255, 0.12);
  color: inherit;
}

.arena-npl-btn--ghost:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.12);
}

.arena-npl-btn--close {
  background: rgba(255, 255, 255, 0.07);
  color: inherit;
  width: 32px;
  height: 32px;
  padding: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.arena-npl-btn--close:hover {
  background: rgba(239, 68, 68, 0.25);
  color: #fecaca;
}
</style>
