<template>
  <div class="flex flex-col w-full h-[680px] sm:h-[780px] md:h-[860px]">
    <div class="flex justify-end gap-1.5 mb-2 flex-shrink-0">
      <button type="button" @click="hideAll" class="md-outlined-button !h-7 !px-2.5 !text-[12.5px]">{{ t('chart.hideAll') }}</button>
      <button type="button" @click="showAll" class="md-outlined-button !h-7 !px-2.5 !text-[12.5px]">{{ t('chart.showAll') }}</button>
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
import { isDark } from '../../theme.js';
import { useI18n } from '../../i18n.js';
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
let activeDatasetIndex = null
const MAX_POINTS_PER_DATASET = 500

function withAlpha(hex, alphaHex) {
  if (typeof hex !== 'string' || !hex.startsWith('#') || hex.length !== 7) return hex
  return `${hex}${alphaHex}`
}

function applyDatasetHighlight(chartInstance, focusedIndex) {
  if (!chartInstance) return
  chartInstance.data.datasets.forEach((ds, idx) => {
    const base = ds._baseColor
    if (!base) return
    if (focusedIndex === null || focusedIndex === undefined) {
      ds.borderColor = base
      ds.backgroundColor = base
      ds.borderWidth = 1.75
    } else if (idx === focusedIndex) {
      ds.borderColor = base
      ds.backgroundColor = base
      ds.borderWidth = 2.6
    } else {
      ds.borderColor = withAlpha(base, '33')
      ds.backgroundColor = withAlpha(base, '33')
      ds.borderWidth = 1.25
    }
  })
  chartInstance.update('none')
}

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

// Light palette (20)
const lightColorPalette = [
  '#0E7490', // T1
  '#E11D48', // T2
  '#1D4ED8', // T3
  '#B46904', // T4
  '#4C1D95', // T5
  '#059669', // T6
  '#991B1B', // T7
  '#365314', // T8
  '#A21CAF', // T9
  '#1E293B', // T10
  '#0284C7',
  '#DB2777',
  '#0F766E',
  '#B45309',
  '#4338CA',
  '#15803D',
  '#EA580C',
  '#578B0B',
  '#6D28D9',
  '#713F12'
];

// Dark palette (20)
const darkColorPalette = [
  '#22D3EE', // T1
  '#FB7185', // T2
  '#60A5FA', // T3
  '#FDE047', // T4
  '#E879F9', // T5
  '#34D399', // T6
  '#FB923C', // T7
  '#65A30D', // T8
  '#E2E8F0', // T9
  '#C49A6C', // T10
  '#67E8F9',
  '#F472B6',
  '#818CF8',
  '#FBBF24',
  '#D8B4FE',
  '#4ADE80',
  '#FB567A',
  '#2DD4BF',
  '#A78BFA',
  '#FCA5A5'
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

function seriesSortScore(userSeries) {
  const pts = userSeries?.points || []
  if (!pts.length) return 0
  const lastPt = pts[pts.length - 1]?.pt
  if (typeof lastPt === 'number' && Number.isFinite(lastPt)) return lastPt
  return pts.reduce((max, p) => (typeof p?.pt === 'number' && p.pt > max ? p.pt : max), 0)
}

function buildDatasets(series, event) {
  if (!series) return []
  const palette = isDark.value ? darkColorPalette : lightColorPalette
  const surfaceColor = cssVar('--md-sys-color-surface') || (isDark.value ? '#161a22' : '#ffffff')
  // sort desc by latest/max PT
  const orderedUids = Object.keys(series).sort((a, b) => {
    const diff = seriesSortScore(series[b]) - seriesSortScore(series[a])
    return diff !== 0 ? diff : String(a).localeCompare(String(b))
  })
  return orderedUids.map((uid, index) => {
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
      pointHoverBorderColor: surfaceColor,
      pointHoverBorderWidth: 2,
      borderWidth: 1.75,
      borderColor: color,
      backgroundColor: color,
      _baseColor: color
    }
  })
}

const draw = () => {
  if (!canvasRef.value || !props.currentEvent) return

  const currentEventId = props.currentEvent.event_id
  const eventChanged = currentEventId !== lastEventId
  const datasets = buildDatasets(props.series, props.currentEvent)

  const gridColor = cssVar('--chart-grid') || (isDark.value ? 'rgba(226, 232, 240, 0.08)' : 'rgba(15, 23, 42, 0.07)')
  const tickColor = cssVar('--chart-axis') || cssVar('--md-sys-color-on-surface-variant') || (isDark.value ? '#94a3b8' : '#5b6472')
  const labelColor = cssVar('--md-sys-color-on-surface') || (isDark.value ? '#e5e7eb' : '#0f172a')
  const tooltipText = cssVar('--chart-tooltip-text') || labelColor
  const tooltipOpts = {
    backgroundColor: cssVar('--chart-tooltip-bg') || cssVar('--md-sys-color-surface-popover') || (isDark.value ? '#1f2532' : '#ffffff'),
    titleColor: tooltipText,
    bodyColor: tooltipText,
    borderColor: cssVar('--chart-tooltip-border') || cssVar('--md-sys-color-outline-variant') || (isDark.value ? '#252b37' : '#e2e8f0'),
    borderWidth: 1,
    padding: { x: 10, y: 8 },
    cornerRadius: 6,
    boxPadding: 5,
    caretSize: 5,
    displayColors: true,
    multiKeyBackground: 'transparent',
    titleFont: { size: 13, weight: '600' },
    bodyFont: { size: 13 },
    callbacks: {
      label(ctx) {
        const name = ctx.dataset?.label || ''
        const val = typeof ctx.parsed?.y === 'number' ? ctx.parsed.y.toLocaleString() : ctx.parsed?.y
        return ` ${name}: ${val}`
      }
    }
  }

  if (chart && !eventChanged) {
    // update in place
    activeDatasetIndex = null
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

  // recreate on event change
  if (chart) {
    chart.destroy()
    chart = null
  }
  activeDatasetIndex = null

  if (datasets.length === 0) return

  chart = new Chart(canvasRef.value.getContext('2d'), {
    type: 'line',
    data: { datasets },
    options: {
      maintainAspectRatio: false,
      responsive: true,
      animation: false,
      interaction: {
        mode: 'nearest',
        intersect: false
      },
      onHover(_event, elements, chartInstance) {
        const nextIdx = elements.length > 0 ? elements[0].datasetIndex : null
        if (nextIdx !== activeDatasetIndex) {
          activeDatasetIndex = nextIdx
          applyDatasetHighlight(chartInstance, activeDatasetIndex)
        }
      },
      plugins: {
        legend: {
          position: 'top',
          fullSize: true,
          onHover(_event, legendItem, legend) {
            if (activeDatasetIndex !== legendItem.datasetIndex) {
              activeDatasetIndex = legendItem.datasetIndex
              applyDatasetHighlight(legend.chart, activeDatasetIndex)
            }
          },
          onLeave(_event, _legendItem, legend) {
            if (activeDatasetIndex !== null) {
              activeDatasetIndex = null
              applyDatasetHighlight(legend.chart, null)
            }
          },
          labels: {
            boxWidth: 10,
            boxHeight: 10,
            usePointStyle: true,
            pointStyle: 'rectRounded',
            padding: 12,
            font: { size: 12.5 },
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
          ticks: { color: tickColor, padding: 6, font: { size: 12 } },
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
            font: { size: 12 },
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

  if (controlsRef.value && chart.chartArea) {
    controlsRef.value.style.left = `${chart.chartArea.left + 8}px`
    controlsRef.value.style.top = `${chart.chartArea.top + 8}px`
  }
}

function handleCanvasLeave() {
  if (chart && activeDatasetIndex !== null) {
    activeDatasetIndex = null
    applyDatasetHighlight(chart, null)
  }
}

onMounted(() => {
  draw()
  canvasRef.value?.addEventListener('mouseleave', handleCanvasLeave)
})

onBeforeUnmount(() => {
  canvasRef.value?.removeEventListener('mouseleave', handleCanvasLeave)
  if (chart) {
    chart.destroy()
  }
})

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
  background-color: color-mix(in srgb, var(--md-sys-color-surface) 88%, transparent);
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
  border: 1px solid var(--md-sys-color-outline);
  box-shadow: 0 1px 3px rgba(15, 23, 42, 0.08);
  transition: background-color 0.14s ease, color 0.14s ease, border-color 0.14s ease;
}
.chart-ctrl-btn:hover {
  color: var(--md-sys-color-on-surface);
  background-color: var(--md-sys-color-surface-container-high);
  border-color: var(--md-sys-color-primary);
}
</style>
