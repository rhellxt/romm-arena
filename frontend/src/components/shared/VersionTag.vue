<script setup lang="ts">
// Renders the running RomM Arena version. Pass `link` to render as an anchor to
// its release notes.
import { useArenaVersionDisplay } from "@/arena/about";

defineOptions({ inheritAttrs: false });

withDefaults(
  defineProps<{
    link?: boolean;
  }>(),
  { link: false },
);

// Arena: the fork's own version, not upstream's.
const { version, href: releaseHref } = useArenaVersionDisplay();
</script>

<template>
  <a
    v-if="link"
    v-bind="$attrs"
    :href="releaseHref"
    target="_blank"
    rel="noopener noreferrer"
    class="version-tag version-tag--link"
  >
    {{ version }}
  </a>
  <span v-else v-bind="$attrs" class="version-tag">
    {{ version }}
  </span>
</template>

<style scoped>
.version-tag {
  color: var(--r-color-fg-muted);
  font-family: var(--r-font-family-mono);
  font-size: var(--r-font-size-xs);
  letter-spacing: 0.02em;
}

.version-tag--link {
  text-decoration: none;
  transition: color var(--r-motion-fast) var(--r-motion-ease-out);
}

.version-tag--link:hover {
  color: var(--r-color-brand-primary);
}
</style>
