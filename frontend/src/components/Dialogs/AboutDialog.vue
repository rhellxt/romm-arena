<script setup lang="ts">
// v2 AboutDialog: emitter-driven. Replaces the v1 AboutDialog in the v2
// GlobalDialogs stack so the "About" entry in UserMenu renders the v2 glass
// panel instead of the legacy card.
import { useResizeObserver } from "@vueuse/core";
import { ref, watch } from "vue";
import { useI18n } from "vue-i18n";
import { useArenaAboutLinks } from "@/arena/about";
import { useEmitterEvent } from "@/composables/useEmitterEvent";
import { RDialog, RIcon, RImage, RTooltip } from "@/lib";

defineOptions({ inheritAttrs: false });

const { t } = useI18n();
const show = ref(false);

const openHandler = () => {
  show.value = true;
};
useEmitterEvent("showAboutDialog", openHandler);

function closeDialog() {
  show.value = false;
}

// Arena: the tiles describe RomM Arena and credit RomM as its base.
const links = useArenaAboutLinks();

// Which tiles cut their value off, and then show it in full. Measured whenever
// the grid lays out or a value changes, as RTooltip decides on the pointer's arrival.
const grid = ref<HTMLElement | null>(null);
const truncated = ref<boolean[]>([]);

function measure() {
  truncated.value = Array.from(
    grid.value?.querySelectorAll(".r-about__value") ?? [],
    (value) => value.scrollWidth > value.clientWidth,
  );
}

useResizeObserver(grid, measure);
watch(() => links.value.map((link) => link.value), measure, { flush: "post" });
</script>

<template>
  <RDialog
    v-model="show"
    icon="mdi-help-circle-outline"
    width="520"
    @close="closeDialog"
  >
    <template #header>
      <span>{{ t("arena.about.title") }}</span>
    </template>
    <template #content>
      <div ref="grid" class="r-about">
        <a
          v-for="(link, index) in links"
          :key="link.label"
          :href="link.href"
          target="_blank"
          rel="noopener noreferrer"
          class="r-about__tile"
        >
          <div class="r-about__icon">
            <RImage
              v-if="link.isotipo"
              src="/assets/isotipo.svg"
              alt="RomM"
              :width="18"
              :height="18"
              contain
            />
            <RIcon v-else-if="link.icon" :icon="link.icon" size="18" />
          </div>
          <div class="r-about__meta">
            <span class="r-about__label">{{ link.label }}</span>
            <span class="r-about__value">{{ link.value }}</span>
          </div>
          <RIcon icon="mdi-open-in-new" size="14" class="r-about__chev" />
          <RTooltip
            activator="parent"
            :text="link.value"
            :disabled="!truncated[index]"
          />
        </a>
      </div>
    </template>
  </RDialog>
</template>

<style scoped>
.r-about {
  display: grid;
  /* A 0 minimum, so a long value (a branch name) truncates instead of
     widening its column past the dialog. */
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.r-about__tile {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: var(--r-radius-md);
  background: var(--r-color-bg-elevated);
  border: 1px solid var(--r-color-border);
  text-decoration: none;
  color: inherit;
  transition:
    background var(--r-motion-fast) var(--r-motion-ease-out),
    border-color var(--r-motion-fast) var(--r-motion-ease-out),
    transform var(--r-motion-fast) var(--r-motion-ease-out);
}
.r-about__tile:hover {
  background: var(--r-color-surface);
  border-color: var(--r-color-border-strong);
  transform: translateY(-1px);
}

.r-about__icon {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  background: var(--r-color-surface);
  color: var(--r-color-fg);
  flex-shrink: 0;
}

.r-about__meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
  flex: 1;
}

.r-about__label {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--r-color-fg-muted);
}

.r-about__value {
  font-size: 13px;
  font-weight: var(--r-font-weight-semibold);
  color: var(--r-color-brand-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.r-about__chev {
  color: var(--r-color-fg-muted);
}
.r-about__tile:hover .r-about__chev {
  color: var(--r-color-fg);
}

html[data-bp~="xs"] .r-about {
  grid-template-columns: minmax(0, 1fr);
}
</style>
