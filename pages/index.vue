<template>
  <Themed name="HomeView" />
</template>

<script setup>
const title = "Tyler Ingersoll | Frontend Engineering & Drums";
const description =
  "Tyler Ingersoll is a software engineering director at Best Egg who still contributes daily to frontend code. He’s also played drums for more than 30 years.";

useSeoMeta({
  title,
  description,
  ogTitle: title,
  ogDescription: description,
  twitterTitle: title,
  twitterDescription: description,
});
</script>
