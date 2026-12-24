<script setup lang="ts">
import { storeToRefs } from "pinia";
import { computed, onMounted, ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { useRouter } from "vue-router";
import { useArenaStore } from "@/arena/store";
import { RIcon } from "@/lib";

const { t } = useI18n();
const router = useRouter();
const arenaStore = useArenaStore();
const { config, loaded } = storeToRefs(arenaStore);

const copied = ref(false);
const serverOrigin = computed(() => window.location.origin);

const showStreaming = computed(
  () =>
    config.value.streaming_configured && config.value.guide_streaming_enabled,
);
const showOnDemandNote = computed(
  () => showStreaming.value && config.value.guide_streaming_ondemand_enabled,
);
const customIntroParagraphs = computed(() =>
  config.value.guide_custom_intro
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean),
);

async function copyOrigin(): Promise<void> {
  try {
    await navigator.clipboard.writeText(serverOrigin.value);
    copied.value = true;
    window.setTimeout(() => {
      copied.value = false;
    }, 2200);
  } catch {
    // Ignore clipboard permission errors on insecure origins.
  }
}

function redirectIfDisabled(): void {
  if (loaded.value && !config.value.guide_enabled) {
    void router.replace("/");
  }
}

onMounted(redirectIfDisabled);
watch([loaded, () => config.value.guide_enabled], redirectIfDisabled);
</script>

<template>
  <div
    v-if="config.guide_enabled"
    class="arena-guide"
    :class="{ 'arena-guide--neon': config.theme === 'neon' }"
  >
    <header class="arena-guide__head">
      <img
        :src="config.logo_url || '/assets/isotipo.svg'"
        :alt="config.instance_title"
        class="arena-guide__logo"
      />
      <div>
        <h1 class="arena-guide__title">
          {{ t("arena.guide.title") }} ·
          <span class="arena-guide__accent">{{ config.instance_title }}</span>
        </h1>
        <p class="arena-guide__subtitle">
          {{
            showStreaming
              ? t("arena.guide.subtitle")
              : t("arena.guide.subtitleNoStreaming")
          }}
        </p>
      </div>
    </header>

    <!-- Intro Card -->
    <section class="arena-guide-box r-card-fade" style="--card-fade-i: 0">
      <h2 class="arena-guide-box__title">
        <RIcon
          icon="mdi-controller"
          :size="20"
          class="arena-guide-icon--cyan"
        />
        {{ t("arena.guide.introTitle", { name: config.instance_title }) }}
      </h2>
      <template v-if="customIntroParagraphs.length">
        <p
          v-for="(paragraph, idx) in customIntroParagraphs"
          :key="idx"
          class="arena-guide-box__p"
        >
          {{ paragraph }}
        </p>
      </template>
      <template v-else>
        <p class="arena-guide-box__p">
          {{ t("arena.guide.introP1", { name: config.instance_title }) }}
        </p>
        <p class="arena-guide-box__p">
          {{
            showStreaming
              ? t("arena.guide.introP2")
              : t("arena.guide.introP2NoStreaming")
          }}
        </p>
      </template>
    </section>

    <!-- Play Methods Card -->
    <section
      class="arena-guide-box arena-guide-box--magenta r-card-fade"
      style="--card-fade-i: 1"
    >
      <h2 class="arena-guide-box__title">
        <RIcon
          icon="mdi-lightning-bolt"
          :size="20"
          class="arena-guide-icon--gold"
        />
        {{
          showStreaming
            ? t("arena.guide.howTitle")
            : t("arena.guide.howTitleNoStreaming")
        }}
      </h2>
      <p class="arena-guide-box__p">
        {{
          showStreaming
            ? t("arena.guide.howSubtitle")
            : t("arena.guide.howSubtitleNoStreaming")
        }}
      </p>

      <div class="arena-methods-grid">
        <article
          class="arena-method-card arena-method-card--magenta r-card-fade"
          style="--card-fade-i: 1"
        >
          <span class="arena-method-badge arena-method-badge--magenta">
            {{ t("arena.guide.ejs.badge") }}
          </span>
          <h3>{{ t("arena.guide.ejs.title") }}</h3>
          <ul class="arena-method-list arena-method-list--magenta">
            <li>{{ t("arena.guide.ejs.p1") }}</li>
            <li>{{ t("arena.guide.ejs.p2") }}</li>
            <li>{{ t("arena.guide.ejs.p3") }}</li>
            <li>
              {{
                showStreaming
                  ? t("arena.guide.ejs.p4")
                  : t("arena.guide.ejs.p4NoStreaming")
              }}
            </li>
          </ul>
        </article>

        <article
          v-if="showStreaming"
          class="arena-method-card arena-method-card--purple r-card-fade"
          style="--card-fade-i: 2"
        >
          <span class="arena-method-badge arena-method-badge--purple">
            {{ t("arena.guide.streaming.badge") }}
          </span>
          <h3>{{ t("arena.guide.streaming.title") }}</h3>
          <ul class="arena-method-list arena-method-list--purple">
            <li>{{ t("arena.guide.streaming.p1") }}</li>
            <li v-if="showOnDemandNote">
              {{
                config.guide_custom_streaming_note ||
                t("arena.guide.streaming.p2")
              }}
            </li>
            <li>{{ t("arena.guide.streaming.p3") }}</li>
          </ul>
        </article>

        <article
          class="arena-method-card arena-method-card--cyan r-card-fade"
          :style="{ '--card-fade-i': showStreaming ? 3 : 2 }"
        >
          <span class="arena-method-badge arena-method-badge--cyan">
            {{ t("arena.guide.romp.badge") }}
          </span>
          <h3>{{ t("arena.guide.romp.title") }}</h3>
          <ul class="arena-method-list arena-method-list--cyan">
            <li>{{ t("arena.guide.romp.p1") }}</li>
            <li>{{ t("arena.guide.romp.p2") }}</li>
            <li>{{ t("arena.guide.romp.p3") }}</li>
            <li>{{ t("arena.guide.romp.p4") }}</li>
          </ul>
        </article>
      </div>
    </section>

    <!-- RomP Install & Connect Tutorial -->
    <section class="arena-guide-box r-card-fade" style="--card-fade-i: 2">
      <h2 class="arena-guide-box__title">
        <RIcon icon="mdi-laptop" :size="20" class="arena-guide-icon--cyan" />
        {{ t("arena.guide.rompTutorial.title") }}
      </h2>
      <p class="arena-guide-box__p">
        {{
          t("arena.guide.rompTutorial.subtitle", {
            name: config.instance_title,
          })
        }}
      </p>

      <div class="arena-copy-bar">
        <div class="arena-copy-bar__info">
          <span class="arena-copy-bar__label">
            {{ t("arena.guide.rompTutorial.serverLabel") }}
          </span>
          <code class="arena-copy-bar__url">{{ serverOrigin }}</code>
        </div>
        <button type="button" class="arena-copy-btn" @click="copyOrigin">
          {{
            copied
              ? t("arena.guide.rompTutorial.copied")
              : t("arena.guide.rompTutorial.copy")
          }}
        </button>
      </div>

      <ol class="arena-steps-list">
        <li class="arena-step-card">
          <span class="arena-step-num">1</span>
          <div class="arena-step-body">
            <strong>{{ t("arena.guide.rompTutorial.step1Title") }}</strong>
            <p>
              {{ t("arena.guide.rompTutorial.step1Text") }}
              <a
                href="https://github.com/rhellxt/RomP-Netplay/releases"
                target="_blank"
                rel="noopener noreferrer"
                class="arena-guide-link"
              >
                github.com/rhellxt/RomP-Netplay/releases
              </a>
            </p>
            <div class="arena-os-grid">
              <div class="arena-os-card">
                <strong>{{ t("arena.guide.rompTutorial.winTitle") }}</strong>
                <p>{{ t("arena.guide.rompTutorial.winText") }}</p>
              </div>
              <div class="arena-os-card">
                <strong>{{ t("arena.guide.rompTutorial.linuxTitle") }}</strong>
                <p>{{ t("arena.guide.rompTutorial.linuxText") }}</p>
              </div>
            </div>
          </div>
        </li>

        <li class="arena-step-card">
          <span class="arena-step-num">2</span>
          <div class="arena-step-body">
            <strong>{{ t("arena.guide.rompTutorial.step2Title") }}</strong>
            <p>
              {{
                t("arena.guide.rompTutorial.step2Text", {
                  origin: serverOrigin,
                })
              }}
            </p>
          </div>
        </li>

        <li class="arena-step-card">
          <span class="arena-step-num">3</span>
          <div class="arena-step-body">
            <strong>{{ t("arena.guide.rompTutorial.step3Title") }}</strong>
            <p>{{ t("arena.guide.rompTutorial.step3Text") }}</p>
          </div>
        </li>

        <li class="arena-step-card">
          <span class="arena-step-num">4</span>
          <div class="arena-step-body">
            <strong>{{ t("arena.guide.rompTutorial.step4Title") }}</strong>
            <p>{{ t("arena.guide.rompTutorial.step4Text") }}</p>
          </div>
        </li>
      </ol>
    </section>

    <!-- RetroAchievements -->
    <section
      class="arena-guide-box arena-guide-box--magenta r-card-fade"
      style="--card-fade-i: 3"
    >
      <h2 class="arena-guide-box__title">
        <RIcon icon="mdi-trophy" :size="20" class="arena-guide-icon--gold" />
        {{ t("arena.guide.ra.title") }}
      </h2>
      <p class="arena-guide-box__p">{{ t("arena.guide.ra.intro") }}</p>

      <div class="arena-ra-grid">
        <article class="arena-sub-card">
          <h3>{{ t("arena.guide.ra.howTitle") }}</h3>
          <ul class="arena-method-list arena-method-list--cyan">
            <li>{{ t("arena.guide.ra.howP1") }}</li>
            <li>{{ t("arena.guide.ra.howP2") }}</li>
          </ul>
        </article>
        <article class="arena-sub-card">
          <h3>{{ t("arena.guide.ra.activateTitle") }}</h3>
          <ul class="arena-method-list arena-method-list--cyan">
            <li>
              {{ t("arena.guide.ra.activateP1") }}
              <a
                href="https://retroachievements.org"
                target="_blank"
                rel="noopener noreferrer"
                class="arena-guide-link"
              >
                retroachievements.org
              </a>
            </li>
            <li>{{ t("arena.guide.ra.activateP2") }}</li>
            <li>{{ t("arena.guide.ra.activateP3") }}</li>
          </ul>
        </article>
      </div>
    </section>

    <!-- FAQ -->
    <section class="arena-guide-box r-card-fade" style="--card-fade-i: 4">
      <h2 class="arena-guide-box__title">
        <RIcon icon="mdi-help" :size="20" class="arena-guide-icon--magenta" />
        {{ t("arena.guide.faq.title") }}
      </h2>
      <div class="arena-faq-list">
        <details class="arena-faq-item">
          <summary>{{ t("arena.guide.faq.q1") }}</summary>
          <p>
            {{
              showStreaming
                ? t("arena.guide.faq.a1Streaming")
                : t("arena.guide.faq.a1")
            }}
          </p>
        </details>
        <details v-if="showOnDemandNote" class="arena-faq-item">
          <summary>{{ t("arena.guide.faq.qOnDemand") }}</summary>
          <p>
            {{
              config.guide_custom_streaming_note ||
              t("arena.guide.faq.aOnDemand")
            }}
          </p>
        </details>
        <details class="arena-faq-item">
          <summary>{{ t("arena.guide.faq.q2") }}</summary>
          <p>{{ t("arena.guide.faq.a2") }}</p>
        </details>
        <details class="arena-faq-item">
          <summary>{{ t("arena.guide.faq.q3") }}</summary>
          <p>{{ t("arena.guide.faq.a3") }}</p>
        </details>
        <details class="arena-faq-item">
          <summary>{{ t("arena.guide.faq.q4") }}</summary>
          <p>{{ t("arena.guide.faq.a4") }}</p>
        </details>
      </div>
    </section>

    <footer class="arena-guide-footer">
      <span>
        {{ config.instance_title }}
        <template v-if="config.instance_subtitle">
          · {{ config.instance_subtitle }}
        </template>
        · {{ t("arena.guide.footer") }}
      </span>
    </footer>
  </div>
</template>

<style scoped>
.arena-guide {
  width: 100%;
  max-width: 1040px;
  margin: 0 auto;
  /* AppLayout already keeps the nav bar's height free above the page. */
  padding: 24px 20px 64px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.arena-guide__head {
  display: flex;
  align-items: center;
  gap: 14px;
}

.arena-guide__logo {
  width: 46px;
  height: 46px;
  object-fit: contain;
  border-radius: 10px;
  flex-shrink: 0;
}

.arena-guide__title {
  margin: 0;
  font-size: 24px;
  font-weight: 800;
  color: var(--r-color-fg-heading);
}

.arena-guide__accent {
  color: var(--r-color-brand-primary);
}

.arena-guide__subtitle {
  margin: 4px 0 0;
  font-size: 13.5px;
  color: var(--r-color-fg-muted);
}

.arena-guide-box {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 22px 24px;
  border-radius: 16px;
  background: var(--r-color-bg-elevated);
  border: 1px solid var(--r-color-border);
  backdrop-filter: blur(18px) saturate(130%);
  -webkit-backdrop-filter: blur(18px) saturate(130%);
  overflow-wrap: anywhere;
}

.arena-guide--neon .arena-guide-box {
  background: rgba(14, 12, 26, 0.56);
  border-color: rgba(0, 255, 255, 0.22);
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.35);
}

.arena-guide--neon .arena-guide-box--magenta {
  border-color: rgba(255, 0, 127, 0.26);
}

.arena-guide-box__title {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 9px;
  font-size: 17px;
  font-weight: 700;
  color: var(--r-color-fg-heading);
}

.arena-guide-box__p {
  margin: 0;
  font-size: 14px;
  line-height: 1.6;
  color: var(--r-color-fg-secondary);
}

.arena-guide-icon--cyan {
  color: #00e5ff;
}

.arena-guide-icon--gold {
  color: #facc15;
}

.arena-guide-icon--magenta {
  color: #ff4fa3;
}

.arena-methods-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 270px), 1fr));
  gap: 14px;
  margin-top: 4px;
}

.arena-method-card {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 18px 18px 20px;
  border-radius: 14px;
  background: var(--r-color-surface);
  border: 1px solid var(--r-color-border);
}

.arena-guide--neon .arena-method-card--magenta {
  border-color: rgba(255, 0, 127, 0.28);
  background: linear-gradient(
    180deg,
    rgba(34, 14, 34, 0.44) 0%,
    rgba(12, 11, 24, 0.62) 100%
  );
}

.arena-guide--neon .arena-method-card--purple {
  border-color: rgba(168, 85, 247, 0.42);
  background: linear-gradient(
    180deg,
    rgba(42, 16, 68, 0.48) 0%,
    rgba(14, 11, 28, 0.68) 100%
  );
}

.arena-guide--neon .arena-method-card--cyan {
  border-color: rgba(0, 229, 255, 0.34);
  background: linear-gradient(
    180deg,
    rgba(10, 32, 46, 0.44) 0%,
    rgba(10, 11, 24, 0.64) 100%
  );
}

.arena-method-card h3,
.arena-sub-card h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--r-color-fg-heading);
}

.arena-method-badge {
  align-self: flex-start;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.arena-method-badge--magenta {
  background: rgba(255, 0, 127, 0.2);
  border: 1px solid rgba(255, 0, 127, 0.42);
  color: #ff85c8;
}

.arena-method-badge--purple {
  background: rgba(139, 92, 246, 0.24);
  border: 1px solid rgba(168, 85, 247, 0.48);
  color: #d8b4fe;
}

.arena-method-badge--cyan {
  background: rgba(0, 229, 255, 0.16);
  border: 1px solid rgba(0, 229, 255, 0.4);
  color: #7ef9ff;
}

.arena-method-list {
  margin: 0;
  padding-left: 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  font-size: 13px;
  line-height: 1.55;
  color: var(--r-color-fg-secondary);
}

.arena-method-list--magenta li::marker {
  color: #ff4fa3;
}

.arena-method-list--purple li::marker {
  color: #a855f7;
}

.arena-method-list--cyan li::marker {
  color: #00e5ff;
}

.arena-copy-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
  border-radius: 12px;
  background: rgba(8, 12, 24, 0.58);
  border: 1px solid rgba(0, 229, 255, 0.28);
}

.arena-copy-bar__info {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.arena-copy-bar__label {
  font-size: 11.5px;
  color: var(--r-color-fg-muted);
}

.arena-copy-bar__url {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 14px;
  color: #00e5ff;
  word-break: break-all;
}

.arena-copy-btn {
  padding: 8px 16px;
  border-radius: 10px;
  border: 1px solid rgba(0, 229, 255, 0.5);
  background: linear-gradient(
    135deg,
    rgba(0, 229, 255, 0.2),
    rgba(255, 0, 127, 0.22)
  );
  color: #f4f6ff;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: filter 0.15s ease;
}

.arena-copy-btn:hover {
  filter: brightness(1.15);
}

.arena-steps-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.arena-step-card {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.08);
}

.arena-step-num {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 800;
  background: rgba(255, 0, 127, 0.22);
  border: 1px solid rgba(255, 0, 127, 0.5);
  color: #ff85c8;
  margin-top: 1px;
}

.arena-step-body {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13.5px;
  line-height: 1.55;
  color: var(--r-color-fg-secondary);
}

.arena-step-body strong {
  color: var(--r-color-fg-heading);
}

.arena-step-body p {
  margin: 0;
}

.arena-os-grid,
.arena-ra-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr));
  gap: 12px;
  margin-top: 4px;
}

.arena-os-card,
.arena-sub-card {
  padding: 14px 16px;
  border-radius: 12px;
  background: rgba(8, 10, 22, 0.48);
  border: 1px solid rgba(255, 255, 255, 0.08);
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  line-height: 1.5;
}

.arena-os-card p {
  margin: 0;
  color: var(--r-color-fg-secondary);
}

.arena-guide-link {
  color: #5ff6ff;
  text-decoration: underline;
  text-underline-offset: 2px;
}

.arena-faq-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.arena-faq-item {
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.09);
  overflow: hidden;
}

.arena-faq-item summary {
  list-style: none;
  cursor: pointer;
  padding: 14px 16px;
  font-size: 14px;
  font-weight: 600;
  color: var(--r-color-fg-heading);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.arena-faq-item summary::-webkit-details-marker {
  display: none;
}

.arena-faq-item summary::after {
  content: "+";
  font-size: 18px;
  font-weight: 700;
  color: #00e5ff;
  flex-shrink: 0;
}

.arena-faq-item[open] summary::after {
  content: "−";
  color: #ff4fa3;
}

.arena-faq-item p {
  margin: 0;
  padding: 0 16px 14px;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--r-color-fg-secondary);
}

.arena-guide-footer {
  display: flex;
  justify-content: center;
  padding-top: 8px;
}

.arena-guide-footer span {
  padding: 8px 18px;
  border-radius: 999px;
  font-size: 12.5px;
  color: var(--r-color-fg-muted);
  background: rgba(14, 12, 26, 0.56);
  border: 1px solid rgba(0, 255, 255, 0.2);
}
</style>
