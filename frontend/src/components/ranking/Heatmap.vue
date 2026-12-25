<template>
  <div class="heatmap">
    <!-- 48h heatmap -->
    <div class="flex items-center gap-1.5">
      <span class="heatmap-edge-label flex-shrink-0">{{ t('heatmap.now') }}</span>

      <div class="flex-1 min-w-0 overflow-x-auto heatmap-scroll">
        <div class="heatmap-grid" :style="{ gridTemplateColumns: `repeat(${hours}, minmax(17px, 1fr))` }">
          <div
            v-for="cell in cells"
            :key="cell.index"
            class="heatmap-cell"
            :style="cellStyle(cell)"
            :title="cellTitle(cell)"
          >
            {{ cell.value > 0 ? cell.value : '' }}
          </div>
        </div>
      </div>

      <span class="heatmap-edge-label flex-shrink-0">{{ t('heatmap.ago48h') }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { heatColor } from '../../utils.js'
import { isDark } from '../../theme.js'
import { useI18n } from '../../i18n.js'

const { t } = useI18n()

const props = defineProps({
  counts: { type: Array, default: () => [] }, // index 0: oldest hour
  refTs: { type: [Number, null], default: null }, // latest cell start, UTC ms
  globalMax: { type: Number, default: 0 },
})

const hours = computed(() => props.counts.length)

// newest first
const cells = computed(() => {
  const arr = []
  for (let i = hours.value - 1; i >= 0; i--) {
    arr.push({ index: i, value: props.counts[i] ?? 0 })
  }
  return arr
})

function cellStyle(cell) {
  const intensity = cell.value > 0 && props.globalMax > 0 ? cell.value / props.globalMax : 0
  const { bg, fg } = heatColor(intensity, isDark.value)
  return { backgroundColor: bg, color: fg }
}

function localHourLabel(i) {
  const startUtcMs = props.refTs - (hours.value - 1 - i) * 3600000
  const d = new Date(startUtcMs)
  const pad = n => String(n).padStart(2, '0')
  return `${pad(d.getMonth() + 1)}/${pad(d.getDate())} ${pad(d.getHours())}:00`
}

function cellTitle(cell) {
  const label = localHourLabel(cell.index)
  return t(cell.value === 1 ? 'heatmap.cellTooltipOne' : 'heatmap.cellTooltip', { label, count: cell.value })
}
</script>

<style scoped>
.heatmap-scroll {
  scrollbar-width: thin;
}

.heatmap-grid {
  display: grid;
  gap: 2px;
  width: 100%;
  min-width: max-content;
}

.heatmap-cell {
  aspect-ratio: 1.75 / 1;
  border-radius: 3px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 9.5px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
  line-height: 1;
  cursor: default;
  min-width: 17px;
}

.heatmap-cell:hover {
  outline: 1.5px solid var(--md-sys-color-primary);
  outline-offset: -1px;
  position: relative;
  z-index: 1;
}

.heatmap-edge-label {
  font-size: 11.5px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.01em;
  color: var(--md-sys-color-on-surface-variant);
  white-space: nowrap;
}
</style>
