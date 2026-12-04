<script setup lang="ts">
import { computed } from "vue";
import type { Poi } from "./types";
const props = defineProps<{ ids: string[]; pois: Poi[] }>();
const points = computed(() =>
  props.ids
    .map((id) => props.pois.find((p) => p.id === id))
    .filter((p): p is Poi => !!p),
);
const projected = computed(() => {
  const lat = points.value.map((p) => p.lat),
    lon = points.value.map((p) => p.lon);
  const minX = Math.min(...lon),
    maxX = Math.max(...lon),
    minY = Math.min(...lat),
    maxY = Math.max(...lat);
  const spanX = Math.max(maxX - minX, 0.025),
    spanY = Math.max(maxY - minY, 0.018);
  return points.value.map((p) => ({
    ...p,
    x: 270 + ((p.lon - (minX + maxX) / 2) / spanX) * 400,
    y: 135 - ((p.lat - (minY + maxY) / 2) / spanY) * 150,
  }));
});
</script>
<template>
  <div class="route-map">
    <div class="map-tag">BEIJING <span>SCHEMATIC · OFFLINE</span></div>
    <svg
      viewBox="0 0 560 280"
      role="img"
      aria-label="Schematic route between selected attractions, not street navigation"
    >
      <defs>
        <pattern id="grid" width="28" height="28" patternUnits="userSpaceOnUse">
          <path
            d="M 28 0 L 0 0 0 28"
            fill="none"
            stroke="#c6d9d1"
            stroke-width=".7"
          />
        </pattern>
      </defs>
      <rect width="560" height="280" fill="url(#grid)" />
      <polyline
        :points="projected.map((p) => `${p.x},${p.y}`).join(' ')"
        fill="none"
        stroke="#e77c51"
        stroke-width="3"
        stroke-dasharray="7 5"
      />
      <g v-for="(p, i) in projected" :key="p.id">
        <circle
          :cx="p.x"
          :cy="p.y"
          r="13"
          fill="#173e35"
          stroke="#fff"
          stroke-width="3"
        />
        <text
          :x="p.x"
          :y="p.y + 4"
          text-anchor="middle"
          fill="white"
          font-size="11"
          font-weight="bold"
        >
          {{ i + 1 }}
        </text>
        <text
          :x="p.x + (p.x > 400 ? 8 : p.x < 160 ? -8 : 0)"
          :y="p.y + (i % 2 ? 31 : -26)"
          :text-anchor="p.x > 400 ? 'end' : p.x < 160 ? 'start' : 'middle'"
          class="poi-name"
          font-size="11"
          fill="#173e35"
        >
          {{ p.name }}
        </text>
      </g></svg
    ><small
      >Coordinates have unverified CRS. Lines show visit order, not roads or
      navigation.</small
    >
  </div>
</template>
