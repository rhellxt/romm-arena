<script setup lang="ts">
import { computed } from "vue";
import { useRoute } from "vue-router";
import { useArenaStore } from "@/arena/store";
import { ROUTES } from "@/plugins/routeNames";

const arenaStore = useArenaStore();
const route = useRoute();

const PLAYER_ROUTES = new Set<string>([
  ROUTES.EMULATORJS,
  ROUTES.JSDOS,
  ROUTES.PICO8,
  ROUTES.EASYRPG,
  ROUTES.RUFFLE,
  ROUTES.STREAM,
  ROUTES.STREAM_DESKTOP,
]);

const isNeon = computed(() => arenaStore.config.theme === "neon");
const isPlayerRoute = computed(() =>
  PLAYER_ROUTES.has(String(route.name ?? "")),
);
const visible = computed(() => isNeon.value && !isPlayerRoute.value);
</script>

<template>
  <Teleport to="body">
    <div v-if="visible" class="arena-neon-bg" aria-hidden="true">
      <div class="arena-neon-bg__ring arena-neon-bg__ring--1" />
      <div class="arena-neon-bg__ring arena-neon-bg__ring--2" />
      <div class="arena-neon-bg__ring arena-neon-bg__ring--3" />
      <div class="arena-neon-bg__ring arena-neon-bg__ring--4" />
    </div>
  </Teleport>
</template>

<style scoped>
.arena-neon-bg {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  height: 100lvh;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  background:
    radial-gradient(circle at 14% 18%, rgba(0, 255, 255, 0.1), transparent 44%),
    radial-gradient(circle at 86% 82%, rgba(255, 0, 127, 0.11), transparent 46%),
    radial-gradient(circle at 50% 50%, rgba(139, 0, 255, 0.09), transparent 58%),
    #080711;
}

html.r-light .arena-neon-bg {
  display: none;
}

.arena-neon-bg::before {
  content: "";
  position: absolute;
  inset: 0;
  background-image:
    linear-gradient(rgba(0, 255, 255, 0.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(139, 0, 255, 0.045) 1px, transparent 1px);
  background-size: 46px 46px;
  mask-image: radial-gradient(
    ellipse at center,
    rgba(0, 0, 0, 0.85) 35%,
    rgba(0, 0, 0, 0.2) 100%
  );
  -webkit-mask-image: radial-gradient(
    ellipse at center,
    rgba(0, 0, 0, 0.85) 35%,
    rgba(0, 0, 0, 0.2) 100%
  );
}

.arena-neon-bg__ring {
  position: absolute;
  border-radius: 50%;
  will-change: transform, opacity;
}

.arena-neon-bg__ring--1 {
  width: 60vmax;
  height: 60vmax;
  top: -30vmax;
  left: -20vmax;
  border: 2px solid rgba(0, 255, 255, 0.34);
  box-shadow:
    0 0 28px rgba(0, 255, 255, 0.24),
    inset 0 0 24px rgba(139, 0, 255, 0.14);
  animation: arenaDriftA 22s ease-in-out infinite alternate;
}

.arena-neon-bg__ring--2 {
  width: 48vmax;
  height: 48vmax;
  top: -22vmax;
  right: -18vmax;
  border: 2px solid rgba(255, 0, 127, 0.3);
  box-shadow: 0 0 24px rgba(255, 0, 127, 0.2);
  animation: arenaDriftB 26s ease-in-out infinite alternate;
}

.arena-neon-bg__ring--3 {
  width: 56vmax;
  height: 56vmax;
  bottom: -30vmax;
  right: -16vmax;
  border: 2px solid rgba(255, 0, 127, 0.36);
  box-shadow:
    0 0 30px rgba(255, 0, 127, 0.24),
    inset 0 0 22px rgba(139, 0, 255, 0.16);
  animation: arenaDriftB 24s ease-in-out infinite alternate-reverse;
}

.arena-neon-bg__ring--4 {
  width: 44vmax;
  height: 44vmax;
  bottom: -24vmax;
  left: -14vmax;
  border: 2px solid rgba(0, 255, 255, 0.28);
  box-shadow: 0 0 22px rgba(0, 255, 255, 0.18);
  animation: arenaDriftA 20s ease-in-out infinite alternate-reverse;
}

@keyframes arenaDriftA {
  0% {
    transform: translate3d(-2vmax, -1.5vmax, 0) scale(0.97);
    opacity: 0.72;
  }
  100% {
    transform: translate3d(2.5vmax, 2vmax, 0) scale(1.04);
    opacity: 1;
  }
}

@keyframes arenaDriftB {
  0% {
    transform: translate3d(2vmax, -1vmax, 0) scale(1.03);
    opacity: 0.95;
  }
  100% {
    transform: translate3d(-2.5vmax, 2vmax, 0) scale(0.96);
    opacity: 0.68;
  }
}

@media (prefers-reduced-motion: reduce) {
  .arena-neon-bg__ring {
    animation: none;
  }
}
</style>
