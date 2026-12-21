<script setup lang="ts">
withDefaults(
  defineProps<{
    size?: number;
  }>(),
  {
    size: 20,
  },
);
</script>

<template>
  <svg
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 24 24"
    :width="size"
    :height="size"
    fill="none"
    stroke="currentColor"
    stroke-width="2"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path
      d="M6.5 11.5h11a3.2 3.2 0 0 1 3.1 2.4l.9 3.6a2.3 2.3 0 0 1-2.2 2.9c-.8 0-1.5-.4-2-1l-1.4-1.7a1.5 1.5 0 0 0-1.2-.6H9.3a1.5 1.5 0 0 0-1.2.6l-1.4 1.7c-.5.6-1.2 1-2 1a2.3 2.3 0 0 1-2.2-2.9l.9-3.6a3.2 3.2 0 0 1 3.1-2.4z"
    />
    <path d="M7.5 14v3M6 15.5h3" />
    <circle cx="15.5" cy="14.7" r="0.6" fill="currentColor" />
    <circle cx="17.2" cy="16.3" r="0.6" fill="currentColor" />
    <path d="M9.6 8.3a3.6 3.6 0 0 1 4.8 0" stroke="#84cc16" />
    <path d="M7.4 6.1a6.6 6.6 0 0 1 9.2 0" stroke="#84cc16" />
    <path d="M5.2 3.9a9.6 9.6 0 0 1 13.6 0" stroke="#84cc16" />
  </svg>
</template>
