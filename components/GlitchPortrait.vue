<template>
  <span class="glitch-portrait">
    <img
      src="/profile_portrait.webp"
      :alt="alt"
      width="400"
      height="400"
      fetchpriority="high"
      draggable="false"
    />
    <canvas ref="canvas" width="720" height="720" aria-hidden="true" />
  </span>
</template>

<script setup>
import { ref } from "vue";
import { useGlitchCanvas } from "~/composables/useGlitchCanvas";

defineProps({
  alt: { type: String, required: true },
});

const canvas = ref(null);
useGlitchCanvas(canvas, "/profile_portrait_glitch.webp");
</script>

<style lang="scss" scoped>
.glitch-portrait {
  position: relative;
  display: block;
  overflow: hidden;

  img,
  canvas {
    display: block;
    width: 100%;
    height: 100%;
    object-fit: cover;
  }

  canvas {
    position: absolute;
    inset: 0;
    visibility: hidden;
    pointer-events: none;
  }

  @media print {
    canvas {
      display: none;
    }
  }
}
</style>
