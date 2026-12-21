<script setup lang="ts">
// AuthCard: the translucent card frame used by every auth view
// (Login / Register / ResetPassword / Setup). Wraps RCard, the logo,
// and the padded inner column. Views drop their form content into the
// default slot.
import { storeToRefs } from "pinia";
import { useArenaStore } from "@/arena/store";
import { RCard, RImage } from "@/lib";

defineOptions({ inheritAttrs: false });

const { config: arenaConfig } = storeToRefs(useArenaStore());
</script>

<template>
  <RCard v-bind="$attrs" class="auth-card" variant="elevated" elevation="4">
    <div class="auth-card__inner">
      <RImage
        :src="arenaConfig.logo_url || '/assets/isotipo.svg'"
        :width="112"
        class="auth-card__logo"
        :alt="arenaConfig.instance_title || 'RomM'"
      />
      <div
        v-if="arenaConfig.instance_title || arenaConfig.instance_subtitle"
        class="auth-card__branding"
      >
        <h1 v-if="arenaConfig.instance_title" class="auth-card__title">
          {{ arenaConfig.instance_title }}
        </h1>
        <p v-if="arenaConfig.instance_subtitle" class="auth-card__subtitle">
          {{ arenaConfig.instance_subtitle }}
        </p>
      </div>
      <slot />
    </div>
  </RCard>
</template>

<style scoped>
.auth-card {
  width: 100%;
  max-width: 440px;
  /* Flex item in the centred auth stage: allow it to shrink below its
     content's min width on phones narrower than the card, so it never spills
     past the viewport. */
  min-width: 0;
  border-radius: var(--r-radius-lg) !important;
  box-shadow: var(--r-elev-4) !important;
  background: linear-gradient(
    180deg,
    color-mix(in srgb, var(--r-color-canvas-bg-deep) 65%, transparent) 0%,
    color-mix(in srgb, var(--r-color-canvas-bg-deep) 65%, transparent) 100%
  );
}

.auth-card__inner {
  padding: var(--r-space-8) var(--r-space-6);
  display: flex;
  flex-direction: column;
  gap: var(--r-space-4);
}

.auth-card__logo {
  margin: 0 auto var(--r-space-1);
  object-fit: contain;
  border-radius: 14px;
  filter: drop-shadow(
    0 0 18px color-mix(in srgb, var(--r-color-brand-primary) 35%, transparent)
  );
}

.auth-card__branding {
  text-align: center;
  margin-top: calc(var(--r-space-1) * -1);
  margin-bottom: var(--r-space-1);
}

.auth-card__title {
  margin: 0;
  font-size: 20px;
  font-weight: 800;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  background: linear-gradient(90deg, #00ffff 0%, #c084fc 55%, #ff4fa3 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.auth-card__subtitle {
  margin: 4px 0 0;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.22em;
  text-transform: uppercase;
  color: #7ef9ff;
}
</style>
