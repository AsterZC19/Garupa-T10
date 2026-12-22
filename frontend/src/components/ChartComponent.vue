<template>
  <div class="flex flex-col w-full h-[680px] sm:h-[780px] md:h-[860px]">
    <div class="flex justify-end gap-1.5 mb-2 flex-shrink-0">
      <button type="button" @click="hideAll" class="md-outlined-button !h-7 !px-2.5 !text-xs">{{ t('chart.hideAll') }}</button>
      <button type="button" @click="showAll" class="md-outlined-button !h-7 !px-2.5 !text-xs">{{ t('chart.showAll') }}</button>
    </div>
    <div class="relative flex-1 min-h-0 w-full">
      <canvas ref="canvasRef" class="w-full h-full block"></canvas>
      <div ref="controlsRef" class="absolute flex items-start gap-1.5" style="left: -9999px; top: 0;">
        <div class="flex flex-col gap-1">
          <button type="button" @click="zoomIn" class="chart-ctrl-btn" aria-label="Zoom in">
            <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round"><path d="M8 3.5v9M3.5 8h9" /></svg>
          </button>
          <button type="button" @click="zoomOut" class="chart-ctrl-btn" aria-label="Zoom out">
            <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round"><path d="M3.5 8h9" /></svg>
          </button>
          <button type="button" @click="resetZoom" class="chart-ctrl-btn" aria-label="Reset zoom">
            <svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 8a4.5 4.5 0 1 1 1.32 3.18M3.5 11.5V8H7" /></svg>
          </button>
        </div>
        <div class="grid grid-cols-3 gap-1">
          <button type="button" @click="panChart(0, 50)" class="chart-ctrl-btn col-start-2" aria-label="Pan up">
            <svg width="11" height="11" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10l4-4 4 4" /></svg>
          </button>
          <button type="button" @click="panChart(50, 0)" class="chart-ctrl-btn col-start-1 row-start-2" aria-label="Pan left">
            <svg width="11" height="11" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M10 4L6 8l4 4" /></svg>
          </button>
          <button type="button" @click="panChart(-50, 0)" class="chart-ctrl-btn col-start-3 row-start-2" aria-label="Pan right">
            <svg width="11" height="11" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M6 4l4 4-4 4" /></svg>
          </button>
          <button type="button" @click="panChart(0, -50)" class="chart-ctrl-btn col-start-2 row-start-3" aria-label="Pan down">
            <svg width="11" height="11" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6l4 4 4-4" /></svg>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onBeforeUnmount, watch, ref, computed } from 'vue'
import { Chart, LineController, LineElement, PointElement, TimeScale, LinearScale, Legend, Tooltip } from 'chart.js'
import 'chartjs-adapter-date-fns';
import { zhCN, ja, enUS } from 'date-fns/locale';
import zoomPlugin from 'chartjs-plugin-zoom';
import { isDark } from '../theme.js';
import { useI18n } from '../i18n.js';
Chart.register(LineController, LineElement, PointElement, TimeScale, LinearScale, Legend, Tooltip, zoomPlugin);

const { locale, t } = useI18n();

const chartDateLocale = computed(() => {
  if (locale.value === 'ja') return ja;
  if (locale.value === 'en') return enUS;
  return zhCN;
});

const props = defineProps({
  series: Object,
  currentEvent: Object
})

const canvasRef = ref(null)
const controlsRef = ref(null)
let chart = null
let lastEventId = null
const MAX_POINTS_PER_DATASET = 500

// MD3 主题变量读取（深色/亮色随 prefers-color-scheme 切换）
function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || null
}

function hideAll() {
  if (!chart) return;
  chart.data.datasets.forEach((_, i) => {
    chart.hide(i);
  });
}

function showAll() {
  if (!chart) return;
  chart.data.datasets.forEach((_, i) => {
    chart.show(i);
  });
}

function resetZoom() {
  if (!chart) return;
  chart.resetZoom();
}

function zoomIn() {
  if (!chart) return;
  chart.zoom(1.1);
}

function zoomOut() {
  if (!chart) return;
  chart.zoom(0.9);
}

function panChart(x, y) {
  if (!chart) return;
  chart.pan({ x, y }, undefined, 'default');
}

// 克制、高区分度的 20 色日间数据可视化调色板
const lightColorPalette = [
  '#0f766e', // Teal
  '#d14975', // Rose
  '#2563a6', // Cerulean
  '#c47a1b', // Amber Ochre
  '#6e54b5', // Slate Violet
  '#1b8ca8', // Teal Cyan
  '#b84239', // Brick Red
  '#56791e', // Moss
  '#3f51b5', // Indigo
  '#a64d8f', // Plum
  '#457b9d', // Steel Blue
  '#cc6b49', // Terracotta
  '#2e7d8a', // Deep Cyan
  '#8c6239', // Bronze
  '#5b6778', // Cool Slate
  '#ad3f6a', // Berry
  '#3a7d44', // Forest
  '#7e57c2', // Muted Purple
  '#1976a3', // Ocean
  '#b85d19'  // Burnt Sienna
];

// 夜间模式高可读柔和调色板（避免过暗或荧光刺眼）
const darkColorPalette = [
  '#2dd4bf', // Soft Teal
  '#e87ba0', // Soft Rose
  '#6aa7eb', // Soft Cerulean
  '#e5a54b', // Soft Amber
  '#a08be3', // Soft Violet
  '#4ebbd6', // Soft Cyan
  '#e07a72', // Soft Coral Red
  '#90b857', // Soft Moss
  '#8095eb', // Soft Indigo
  '#cf82bd', // Soft Plum
  '#78abc9', // Soft Steel
  '#e39476', // Soft Terracotta
  '#64b3bf', // Soft Teal
  '#bf9971', // Soft Bronze
  '#9aa6b8', // Soft Slate
  '#d9799f', // Soft Berry
  '#6cb878', // Soft Forest
  '#b393eb', // Soft Purple
  '#5aa8d4', // Soft Ocean
  '#e08e55'  // Soft Sienna
];

function formatCompactAxis(value) {
  if (typeof value !== 'number') return value
  const abs = Math.abs(value)
  if (abs >= 1_000_000) {
    const num = value / 1_000_000
    return `${Number.isInteger(num) ? num.toFixed(0) : num.toFixed(1)}M`
  }
  if (abs >= 1_000) {
    const num = value / 1_000
    return `${Number.isInteger(num) ? num.toFixed(0) : num.toFixed(0)}K`
  }
  return value.toLocaleString()
}

function downsamplePoints(points, maxPoints) {
  if (!points || points.length <= maxPoints) return points
  const result = [points[0]]
  const inner = points.slice(1, -1)
  const bucketSize = Math.max(1, Math.floor(inner.length / (maxPoints - 2)))
  for (let i = 0; i < inner.length; i += bucketSize) {
    let best = inner[i]
    for (let j = i + 1; j < i + bucketSize && j < inner.length; j++) {
      if (inner[j].pt > best.pt) best = inner[j]
    }
    result.push(best)
  }
  result.push(points[points.length - 1])
  return result
}

function buildDatasets(series, event) {
  if (!series) return []
  const palette = isDark.value ? darkColorPalette : lightColorPalette
  return Object.keys(series).map((uid, index) => {
    const userSeries = series[uid]
    const color = palette[index % palette.length]
    const rawPoints = userSeries.points || []
    const sampled = downsamplePoints(rawPoints, MAX_POINTS_PER_DATASET)
    return {
      label: userSeries.name || uid,
      data: sampled.map(p => ({ x: p.t, y: p.pt })),
      tension: 0.12,
      pointRadius: 0,
      pointHoverRadius: 4,
      pointHoverBorderWidth: 1.5,
      borderWidth: 1.75,
      borderColor: color,
      backgroundColor: color
    }
  })
}

const draw = () => {
  if (!canvasRef.value || !props.currentEvent) return

  const currentEventId = props.currentEvent.event_id
  const eventChanged = currentEventId !== lastEventId
  const datasets = buildDatasets(props.series, props.currentEvent)

  const gridColor = cssVar('--chart-grid') || cssVar('--md-sys-color-outline-variant') || '#e8ebf0'
  const tickColor = cssVar('--chart-axis') || cssVar('--md-sys-color-on-surface-variant') || '#6b7280'
  const labelColor = cssVar('--md-sys-color-on-surface') || '#111827'
  const tooltipText = cssVar('--chart-tooltip-text') || labelColor
  const tooltipOpts = {
    backgroundColor: cssVar('--chart-tooltip-bg') || cssVar('--md-sys-color-surface') || '#ffffff',
    titleColor: tooltipText,
    bodyColor: tooltipText,
    borderColor: cssVar('--chart-tooltip-border') || cssVar('--md-sys-color-outline-variant') || '#d6dae2',
    borderWidth: 1,
    padding: { x: 10, y: 8 },
    cornerRadius: 6,
    boxPadding: 5,
    caretSize: 5,
    displayColors: true,
    titleFont: { size: 12, weight: '600' },
    bodyFont: { size: 12 },
    callbacks: {
      label(ctx) {
        const name = ctx.dataset?.label || ''
        const val = typeof ctx.parsed?.y === 'number' ? ctx.parsed.y.toLocaleString() : ctx.parsed?.y
        return ` ${name}: ${val}`
      }
    }
  }

  if (chart && !eventChanged) {
    // Same event, just update data in place
    chart.data.datasets = datasets
    chart.options.scales.x.grid.color = gridColor
    chart.options.scales.y.grid.color = gridColor
    chart.options.scales.x.ticks.color = tickColor
    chart.options.scales.y.ticks.color = tickColor
    chart.options.scales.x.adapters.date.locale = chartDateLocale.value
    chart.options.plugins.legend.labels.color = labelColor
    Object.assign(chart.options.plugins.tooltip, tooltipOpts)
    chart.update('none')
    return
  }

  // Event changed or first render: full recreate needed
  if (chart) {
    chart.destroy()
    chart = null
  }

  // Don't create chart until we have actual data
  if (datasets.length === 0) return

  chart = new Chart(canvasRef.value.getContext('2d'), {
    type: 'line',
    data: { datasets },
    options: {
      maintainAspectRatio: false,
      responsive: true,
      animation: false,  // Disable animations for performance
      interaction: {
        mode: 'nearest',
        intersect: false
      },
      plugins: {
        legend: {
          position: 'top',
          fullSize: true,
          labels: {
            boxWidth: 10,
            boxHeight: 10,
            usePointStyle: true,
            pointStyle: 'rectRounded',
            padding: 12,
            font: { size: 11.5 },
            color: labelColor
          }
        },
        tooltip: tooltipOpts,
        zoom: {
          limits: {
            x: {
              min: props.currentEvent.start_at,
              max: props.currentEvent.end_at,
            },
            y: {
              min: 0,
            }
          },
          pan: {
            enabled: false,
            mode: 'xy',
          },
          zoom: {
            wheel: { enabled: false },
            drag: { enabled: false },
            pinch: { enabled: false },
            mode: 'xy',
          }
        }
      },
      scales: {
        x: {
          type: 'time',
          min: props.currentEvent.start_at,
          max: props.currentEvent.end_at,
          border: { display: false },
          grid: { color: gridColor, tickLength: 0 },
          ticks: { color: tickColor, padding: 6, font: { size: 11 } },
          adapters: {
            date: {
              locale: chartDateLocale.value
            }
          },
          time: {
            unit: 'day',
            tooltipFormat: 'yyyy-MM-dd HH:mm',
            displayFormats: {
              day: 'MM-dd'
            }
          }
        },
        y: {
          beginAtZero: false,
          border: { display: false },
          grid: { color: gridColor, tickLength: 0 },
          ticks: {
            color: tickColor,
            padding: 8,
            font: { size: 11 },
            callback: formatCompactAxis
          }
        }
      }
    }
  });

  lastEventId = currentEventId

  const calculatedMaxY = chart.scales.y.max
  chart.options.scales.y.max = calculatedMaxY
  chart.options.plugins.zoom.limits.y.max = calculatedMaxY
  chart.update('none')

  // Position controls inside the chart area
  if (controlsRef.value && chart.chartArea) {
    controlsRef.value.style.left = `${chart.chartArea.left + 8}px`
    controlsRef.value.style.top = `${chart.chartArea.top + 8}px`
  }
}

onMounted(draw)

onBeforeUnmount(() => {
  if (chart) {
    chart.destroy()
  }
})

// Shallow watch - only triggers when object references, theme, or locale changes
watch([() => props.series, () => props.currentEvent, isDark, locale], draw, { flush: 'post' })
</script>

<style scoped>
.chart-ctrl-btn {
  width: 1.5rem;
  height: 1.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  color: var(--md-sys-color-on-surface-variant);
  background-color: var(--md-sys-color-surface-container-lowest);
  border: 1px solid var(--md-sys-color-outline-variant);
  box-shadow: var(--md-elevation-1);
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease;
}
.chart-ctrl-btn:hover {
  color: var(--md-sys-color-on-surface);
  background-color: var(--md-sys-color-surface-container-high);
  border-color: var(--md-sys-color-outline);
}
</style>
