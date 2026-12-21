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
    aria-hidden="true"
  >
    <!-- Green wireless signal arcs -->
    <path
      d="M9.6 7.8a3.6 3.6 0 0 1 4.8 0"
      stroke="#84cc16"
      stroke-width="1.8"
      stroke-linecap="round"
    />
    <path
      d="M7.4 5.5a6.6 6.6 0 0 1 9.2 0"
      stroke="#84cc16"
      stroke-width="1.8"
      stroke-linecap="round"
    />
    <path
      d="M5.2 3.2a9.6 9.6 0 0 1 13.6 0"
      stroke="#84cc16"
      stroke-width="1.8"
      stroke-linecap="round"
    />
    <!-- Exact mdi-controller silhouette matching the Platforms nav icon -->
    <g transform="translate(0.96 4.1) scale(0.92)">
      <path
        fill="currentColor"
        fill-rule="evenodd"
        d="M7.97,16L5,19C4.67,19.3 4.23,19.5 3.75,19.5A1.75,1.75 0 0,1 2,17.75V17.5L3,10.12C3.21,7.81 5.14,6 7.5,6H16.5C18.86,6 20.79,7.81 21,10.12L22,17.5V17.75A1.75,1.75 0 0,1 20.25,19.5C19.77,19.5 19.33,19.3 19,19L16.03,16H7.97M7,8V10H5V11H7V13H8V11H10V10H8V8H7M16.5,8A0.75,0.75 0 0,0 15.75,8.75A0.75,0.75 0 0,0 16.5,9.5A0.75,0.75 0 0,0 17.25,8.75A0.75,0.75 0 0,0 16.5,8M14.75,9.75A0.75,0.75 0 0,0 14,10.5A0.75,0.75 0 0,0 14.75,11.25A0.75,0.75 0 0,0 15.5,10.5A0.75,0.75 0 0,0 14.75,9.75M18.25,9.75A0.75,0.75 0 0,0 17.5,10.5A0.75,0.75 0 0,0 18.25,11.25A0.75,0.75 0 0,0 19,10.5A0.75,0.75 0 0,0 18.25,9.75M16.5,11.5A0.75,0.75 0 0,0 15.75,12.25A0.75,0.75 0 0,0 16.5,13A0.75,0.75 0 0,0 17.25,12.25A0.75,0.75 0 0,0 16.5,11.5Z"
      />
    </g>
  </svg>
</template>
