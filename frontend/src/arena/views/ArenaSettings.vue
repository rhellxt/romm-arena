<script setup lang="ts">
import { storeToRefs } from "pinia";
import { ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { useArenaStore } from "@/arena/store";
import { RButton, RIcon, RSelect, RSwitch } from "@/lib";

const { t } = useI18n();
const arenaStore = useArenaStore();
const { config, saving } = storeToRefs(arenaStore);

const instanceTitle = ref(config.value.instance_title);
const instanceSubtitle = ref(config.value.instance_subtitle);
const selectedTheme = ref(config.value.theme);
const publicStatusEnabled = ref(config.value.public_status_enabled);
const publicRecentGamesEnabled = ref(config.value.public_recent_games_enabled);
const recentGamesCount = ref(config.value.recent_games_count);
const recentGamesCountItems = [7, 14, 21, 28].map((count) => ({
  title: String(count),
  value: count,
}));
const guideEnabled = ref(config.value.guide_enabled);
const guideStreamingEnabled = ref(config.value.guide_streaming_enabled);
const guideStreamingOnDemandEnabled = ref(
  config.value.guide_streaming_ondemand_enabled,
);
const guideCustomIntro = ref(config.value.guide_custom_intro);
const guideCustomStreamingNote = ref(config.value.guide_custom_streaming_note);

const fileInputRef = ref<HTMLInputElement | null>(null);
const feedback = ref<{ type: "success" | "error"; message: string } | null>(
  null,
);

watch(
  config,
  (next) => {
    instanceTitle.value = next.instance_title;
    instanceSubtitle.value = next.instance_subtitle;
    selectedTheme.value = next.theme;
    publicStatusEnabled.value = next.public_status_enabled;
    publicRecentGamesEnabled.value = next.public_recent_games_enabled;
    recentGamesCount.value = next.recent_games_count;
    guideEnabled.value = next.guide_enabled;
    guideStreamingEnabled.value = next.guide_streaming_enabled;
    guideStreamingOnDemandEnabled.value = next.guide_streaming_ondemand_enabled;
    guideCustomIntro.value = next.guide_custom_intro;
    guideCustomStreamingNote.value = next.guide_custom_streaming_note;
  },
  { deep: true },
);

function setFeedback(type: "success" | "error", message: string): void {
  feedback.value = { type, message };
}

async function onSave(): Promise<void> {
  feedback.value = null;
  try {
    await arenaStore.updateSettings({
      instance_title: instanceTitle.value.trim(),
      instance_subtitle: instanceSubtitle.value.trim(),
      theme: selectedTheme.value,
      public_status_enabled: publicStatusEnabled.value,
      public_recent_games_enabled: publicRecentGamesEnabled.value,
      recent_games_count: recentGamesCount.value,
      guide_enabled: guideEnabled.value,
      guide_streaming_enabled: guideStreamingEnabled.value,
      guide_streaming_ondemand_enabled: guideStreamingOnDemandEnabled.value,
      guide_custom_intro: guideCustomIntro.value.trim(),
      guide_custom_streaming_note: guideCustomStreamingNote.value.trim(),
    });
    setFeedback("success", t("arena.settings.saved"));
  } catch {
    setFeedback("error", t("arena.settings.errorSave"));
  }
}

function triggerLogoPicker(): void {
  fileInputRef.value?.click();
}

async function onLogoFileChange(event: Event): Promise<void> {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = "";
  if (!file) return;

  feedback.value = null;
  try {
    await arenaStore.uploadLogo(file);
    setFeedback("success", t("arena.settings.logoUploaded"));
  } catch {
    setFeedback("error", t("arena.settings.errorLogo"));
  }
}

async function onRemoveLogo(): Promise<void> {
  feedback.value = null;
  try {
    await arenaStore.deleteLogo();
    setFeedback("success", t("arena.settings.logoRemoved"));
  } catch {
    setFeedback("error", t("arena.settings.errorLogo"));
  }
}
</script>

<template>
  <div class="arena-settings">
    <header class="arena-settings__header">
      <h1 class="arena-settings__title">{{ t("arena.settings.title") }}</h1>
      <p class="arena-settings__subtitle">
        {{ t("arena.settings.subtitle") }}
      </p>
    </header>

    <div
      v-if="feedback"
      class="arena-settings__alert"
      :class="`arena-settings__alert--${feedback.type}`"
      role="status"
    >
      {{ feedback.message }}
    </div>

    <section class="arena-card">
      <h2 class="arena-card__title">
        <RIcon icon="mdi-card-text-outline" :size="20" />
        {{ t("arena.settings.identitySection") }}
      </h2>

      <div class="arena-field">
        <label class="arena-field__label" for="arena-instance-title">
          {{ t("arena.settings.instanceTitleLabel") }}
        </label>
        <input
          id="arena-instance-title"
          v-model="instanceTitle"
          type="text"
          maxlength="80"
          class="arena-input"
          :placeholder="t('arena.settings.instanceTitlePlaceholder')"
        />
        <p class="arena-field__hint">
          {{ t("arena.settings.instanceTitleHint") }}
        </p>
      </div>

      <div class="arena-field">
        <label class="arena-field__label" for="arena-instance-subtitle">
          {{ t("arena.settings.instanceSubtitleLabel") }}
        </label>
        <input
          id="arena-instance-subtitle"
          v-model="instanceSubtitle"
          type="text"
          maxlength="160"
          class="arena-input"
          :placeholder="t('arena.settings.instanceSubtitlePlaceholder')"
        />
        <p class="arena-field__hint">
          {{ t("arena.settings.instanceSubtitleHint") }}
        </p>
      </div>
    </section>

    <section class="arena-card">
      <h2 class="arena-card__title">
        <RIcon icon="mdi-image-outline" :size="20" />
        {{ t("arena.settings.logoSection") }}
      </h2>
      <p class="arena-card__hint">{{ t("arena.settings.logoHint") }}</p>

      <div class="arena-logo-row">
        <div class="arena-logo-preview">
          <img
            :src="config.logo_url || '/assets/isotipo.svg'"
            :alt="config.instance_title"
            class="arena-logo-preview__img"
          />
        </div>
        <div class="arena-logo-actions">
          <span v-if="!config.logo_url" class="arena-field__hint">
            {{ t("arena.settings.logoEmpty") }}
          </span>
          <div class="arena-logo-buttons">
            <RButton
              variant="translucent"
              :disabled="saving"
              @click="triggerLogoPicker"
            >
              {{
                config.logo_url
                  ? t("arena.settings.logoReplace")
                  : t("arena.settings.logoUpload")
              }}
            </RButton>
            <RButton
              v-if="config.logo_url"
              variant="text"
              color="error"
              :disabled="saving"
              @click="onRemoveLogo"
            >
              {{ t("arena.settings.logoRemove") }}
            </RButton>
          </div>
          <input
            ref="fileInputRef"
            type="file"
            accept="image/png,image/jpeg,image/webp,image/svg+xml,image/x-icon"
            class="arena-hidden-input"
            @change="onLogoFileChange"
          />
        </div>
      </div>
    </section>

    <section class="arena-card">
      <h2 class="arena-card__title">
        <RIcon icon="mdi-palette-swatch-outline" :size="20" />
        {{ t("arena.settings.themeSection") }}
      </h2>
      <p class="arena-card__hint">{{ t("arena.settings.themeHint") }}</p>

      <div class="arena-themes">
        <button
          v-for="themeKey in config.available_themes"
          :key="themeKey"
          type="button"
          class="arena-theme-option"
          :class="{
            'arena-theme-option--active': selectedTheme === themeKey,
          }"
          @click="selectedTheme = themeKey"
        >
          <span
            class="arena-theme-swatch"
            :class="`arena-theme-swatch--${themeKey}`"
          />
          <span class="arena-theme-option__body">
            <strong class="arena-theme-option__name">
              {{ t(`arena.settings.themes.${themeKey}.name`) }}
            </strong>
            <span class="arena-theme-option__desc">
              {{ t(`arena.settings.themes.${themeKey}.description`) }}
            </span>
          </span>
        </button>
      </div>
    </section>

    <section class="arena-card">
      <h2 class="arena-card__title">
        <RIcon icon="mdi-monitor-dashboard" :size="20" />
        {{ t("arena.settings.featuresSection") }}
      </h2>
      <div class="arena-toggle-row">
        <div>
          <div class="arena-field__label">
            {{ t("arena.settings.publicStatusLabel") }}
          </div>
          <p class="arena-field__hint">
            {{ t("arena.settings.publicStatusHint") }}
          </p>
        </div>
        <RSwitch v-model="publicStatusEnabled" />
      </div>
      <div class="arena-toggle-row">
        <div>
          <div class="arena-field__label">
            {{ t("arena.settings.publicRecentGamesLabel") }}
          </div>
          <p class="arena-field__hint">
            {{ t("arena.settings.publicRecentGamesHint") }}
          </p>
        </div>
        <RSwitch v-model="publicRecentGamesEnabled" />
      </div>
      <div class="arena-toggle-row">
        <div>
          <div class="arena-field__label">
            {{ t("arena.settings.recentGamesCountLabel") }}
          </div>
          <p class="arena-field__hint">
            {{ t("arena.settings.recentGamesCountHint") }}
          </p>
        </div>
        <RSelect
          v-model="recentGamesCount"
          :items="recentGamesCountItems"
          density="comfortable"
          hide-details
          class="arena-count-select"
          :aria-label="t('arena.settings.recentGamesCountLabel')"
        />
      </div>
    </section>

    <section class="arena-card">
      <h2 class="arena-card__title">
        <RIcon icon="mdi-book-open-variant-outline" :size="20" />
        {{ t("arena.settings.guideSection") }}
      </h2>

      <div class="arena-toggle-row">
        <div>
          <div class="arena-field__label">
            {{ t("arena.settings.guideEnabledLabel") }}
          </div>
          <p class="arena-field__hint">
            {{ t("arena.settings.guideEnabledHint") }}
          </p>
        </div>
        <RSwitch v-model="guideEnabled" />
      </div>

      <template v-if="guideEnabled">
        <div class="arena-field">
          <label class="arena-field__label" for="arena-guide-intro">
            {{ t("arena.settings.guideCustomIntroLabel") }}
          </label>
          <textarea
            id="arena-guide-intro"
            v-model="guideCustomIntro"
            rows="4"
            maxlength="2000"
            class="arena-input arena-textarea"
            :placeholder="`${t('arena.guide.introP1', { name: instanceTitle || config.instance_title })}\n\n${t('arena.guide.introP2NoStreaming')}`"
          />
          <p class="arena-field__hint">
            {{ t("arena.settings.guideCustomIntroHint") }}
          </p>
        </div>

        <div class="arena-toggle-row">
          <div>
            <div class="arena-field__label">
              {{ t("arena.settings.guideStreamingLabel") }}
            </div>
            <p class="arena-field__hint">
              {{
                config.streaming_configured
                  ? t("arena.settings.guideStreamingHint")
                  : t("arena.settings.guideStreamingDisabledNotice")
              }}
            </p>
          </div>
          <RSwitch
            v-model="guideStreamingEnabled"
            :disabled="!config.streaming_configured"
          />
        </div>

        <template v-if="config.streaming_configured && guideStreamingEnabled">
          <div class="arena-toggle-row">
            <div>
              <div class="arena-field__label">
                {{ t("arena.settings.guideOnDemandLabel") }}
              </div>
              <p class="arena-field__hint">
                {{ t("arena.settings.guideOnDemandHint") }}
              </p>
            </div>
            <RSwitch v-model="guideStreamingOnDemandEnabled" />
          </div>

          <div v-if="guideStreamingOnDemandEnabled" class="arena-field">
            <label class="arena-field__label" for="arena-guide-streaming-note">
              {{ t("arena.settings.guideCustomStreamingNoteLabel") }}
            </label>
            <textarea
              id="arena-guide-streaming-note"
              v-model="guideCustomStreamingNote"
              rows="3"
              maxlength="2000"
              class="arena-input arena-textarea"
              :placeholder="t('arena.guide.streaming.p2')"
            />
            <p class="arena-field__hint">
              {{ t("arena.settings.guideCustomStreamingNoteHint") }}
            </p>
          </div>
        </template>
      </template>
    </section>

    <div class="arena-settings__actions">
      <RButton
        variant="flat"
        color="primary"
        :disabled="saving"
        @click="onSave"
      >
        {{ saving ? t("arena.settings.saving") : t("arena.settings.save") }}
      </RButton>
    </div>
  </div>
</template>

<style scoped>
.arena-settings {
  display: flex;
  flex-direction: column;
  gap: var(--r-space-4);
  max-width: 780px;
}

.arena-settings__header {
  display: flex;
  flex-direction: column;
  gap: var(--r-space-1);
}

.arena-settings__title {
  margin: 0;
  font-size: var(--r-font-size-2xl);
  font-weight: var(--r-font-weight-bold);
  color: var(--r-color-fg-heading);
}

.arena-settings__subtitle {
  margin: 0;
  font-size: var(--r-font-size-md);
  color: var(--r-color-fg-muted);
}

.arena-settings__alert {
  padding: var(--r-space-3) var(--r-space-4);
  border-radius: var(--r-radius-md);
  font-size: var(--r-font-size-md);
  border: 1px solid transparent;
}

.arena-settings__alert--success {
  background: color-mix(in srgb, var(--r-color-success) 16%, transparent);
  border-color: color-mix(in srgb, var(--r-color-success) 45%, transparent);
  color: var(--r-color-fg);
}

.arena-settings__alert--error {
  background: color-mix(in srgb, var(--r-color-danger) 16%, transparent);
  border-color: color-mix(in srgb, var(--r-color-danger) 45%, transparent);
  color: var(--r-color-fg);
}

.arena-card {
  display: flex;
  flex-direction: column;
  gap: var(--r-space-3);
  padding: var(--r-space-5);
  border-radius: var(--r-radius-lg);
  background: var(--r-color-bg-elevated);
  border: 1px solid var(--r-color-border);
  backdrop-filter: blur(14px);
}

.arena-card__title {
  margin: 0;
  display: flex;
  align-items: center;
  gap: var(--r-space-2);
  font-size: var(--r-font-size-lg);
  font-weight: var(--r-font-weight-semibold);
  color: var(--r-color-fg-heading);
}

.arena-card__hint {
  margin: 0;
  font-size: var(--r-font-size-sm);
  color: var(--r-color-fg-muted);
}

.arena-field {
  display: flex;
  flex-direction: column;
  gap: var(--r-space-1);
}

.arena-field__label {
  font-size: var(--r-font-size-md);
  font-weight: var(--r-font-weight-medium);
  color: var(--r-color-fg);
}

.arena-field__hint {
  margin: 0;
  font-size: var(--r-font-size-sm);
  color: var(--r-color-fg-muted);
}

.arena-input {
  width: 100%;
  padding: 10px 12px;
  border-radius: var(--r-radius-md);
  border: 1px solid var(--r-color-border-strong);
  background: var(--r-color-surface);
  color: var(--r-color-fg);
  font-size: var(--r-font-size-md);
  outline: none;
  transition: border-color var(--r-motion-fast) ease;
}

.arena-input:focus {
  border-color: var(--r-color-brand-primary);
}

.arena-textarea {
  resize: vertical;
  min-height: 76px;
  font-family: inherit;
  line-height: 1.5;
}

.arena-logo-row {
  display: flex;
  align-items: center;
  gap: var(--r-space-4);
  flex-wrap: wrap;
}

.arena-logo-preview {
  width: 72px;
  height: 72px;
  border-radius: var(--r-radius-md);
  border: 1px solid var(--r-color-border-strong);
  background: var(--r-color-surface);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--r-space-2);
  flex-shrink: 0;
}

.arena-logo-preview__img {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}

.arena-logo-actions {
  display: flex;
  flex-direction: column;
  gap: var(--r-space-2);
}

.arena-logo-buttons {
  display: flex;
  align-items: center;
  gap: var(--r-space-2);
  flex-wrap: wrap;
}

.arena-hidden-input {
  display: none;
}

.arena-themes {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: var(--r-space-3);
}

.arena-theme-option {
  display: flex;
  align-items: center;
  gap: var(--r-space-3);
  padding: var(--r-space-3);
  border-radius: var(--r-radius-md);
  border: 1px solid var(--r-color-border);
  background: var(--r-color-surface);
  color: var(--r-color-fg);
  text-align: left;
  cursor: pointer;
  transition:
    border-color var(--r-motion-fast) ease,
    background var(--r-motion-fast) ease;
}

.arena-theme-option:hover {
  background: var(--r-color-surface-hover);
}

.arena-theme-option--active {
  border-color: var(--r-color-brand-primary);
  box-shadow: 0 0 0 1px var(--r-color-brand-primary);
}

.arena-theme-swatch {
  width: 36px;
  height: 36px;
  border-radius: var(--r-radius-md);
  flex-shrink: 0;
  border: 1px solid rgba(255, 255, 255, 0.2);
}

.arena-theme-swatch--neon {
  background: linear-gradient(135deg, #080711 10%, #00ffff 55%, #ff007f 100%);
}

.arena-theme-swatch--default {
  background: linear-gradient(135deg, #07070f 15%, #7459e3 65%, #a18fff 100%);
}

.arena-theme-option__body {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.arena-theme-option__name {
  font-size: var(--r-font-size-md);
  font-weight: var(--r-font-weight-semibold);
}

.arena-theme-option__desc {
  font-size: var(--r-font-size-sm);
  color: var(--r-color-fg-muted);
}

.arena-toggle-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--r-space-4);
}

.arena-settings__actions {
  display: flex;
  justify-content: flex-end;
}

.arena-count-select {
  flex: 0 0 96px;
  width: 96px;
}
</style>
