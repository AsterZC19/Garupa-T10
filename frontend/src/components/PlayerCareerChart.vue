<template>
  <div class="relative w-full" :class="heightClass">
    <canvas ref="canvasRef" class="w-full h-full block"></canvas>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue';
import {
  Chart,
  LineController,
  LineElement,
  PointElement,
  TimeScale,
  LinearScale,
  Legend,
  Tooltip,
} from 'chart.js';
import 'chartjs-adapter-date-fns';
import { zhCN, ja, enUS } from 'date-fns/locale';
import { isDark } from '../theme.js';
import { useI18n } from '../i18n.js';

Chart.register(LineController, LineElement, PointElement, TimeScale, LinearScale, Legend, Tooltip);

const { locale, t } = useI18n();

const props = defineProps({
  mode: { type: String, default: 'single' }, // 'single' | 'compare'
  datasets: { type: Array, default: () => [] }, // [{ label, points: [{x, y}], isRef }]
  xMin: { type: Number, default: null },
  xMax: { type: Number, default: null },
  heightClass: { type: String, default: 'h-56 sm:h-64' },
});

const canvasRef = ref(null);
let chart = null;

const lightPalette = ['#0f766e', '#d64f7c', '#2563a6', '#c26d1f', '#526580', '#059669'];
const darkPalette = ['#2dd4bf', '#f08cad', '#60a5fa', '#e5a35e', '#94a3b8', '#34d399'];

const chartDateLocale = computed(() => {
  if (locale.value === 'ja') return ja;
  if (locale.value === 'en') return enUS;
  return zhCN;
});

function cssVar(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || null;
}

function buildChartDatasets() {
  const palette = isDark.value ? darkPalette : lightPalette;
  let mainIdx = 0;
  return props.datasets.map((ds) => {
    const isRef = Boolean(ds.isRef);
    const color = isRef
      ? (ds.refRole === 'top1'
          ? (isDark.value ? '#e5b869' : '#c78a20')
          : (cssVar('--chart-axis') || (isDark.value ? '#8a95a6' : '#6b7280')))
      : palette[(mainIdx++) % palette.length];
    return {
      label: ds.label,
      data: ds.points || [],
      borderColor: color,
      backgroundColor: color,
      borderWidth: isRef ? 1.25 : 2,
      borderDash: isRef ? [4, 4] : [],
      pointRadius: (ds.points?.length || 0) <= 1 ? 3 : 0,
      pointHoverRadius: 4,
      pointHoverBorderWidth: 1.5,
      tension: 0.08,
    };
  });
}

function renderChart() {
  if (!canvasRef.value) return;
  if (chart) {
    chart.destroy();
    chart = null;
  }
  const built = buildChartDatasets();
  if (built.length === 0) return;

  const gridColor = cssVar('--chart-grid') || cssVar('--md-sys-color-outline-variant') || '#e2e5ea';
  const tickColor = cssVar('--chart-axis') || cssVar('--md-sys-color-on-surface-variant') || '#6b7280';
  const labelColor = cssVar('--md-sys-color-on-surface') || '#111827';
  const tooltipBg = cssVar('--chart-tooltip-bg') || cssVar('--md-sys-color-surface-container-lowest') || '#ffffff';
  const tooltipBorder = cssVar('--chart-tooltip-border') || gridColor;
  const tooltipText = cssVar('--chart-tooltip-text') || labelColor;
  const tooltipOpts = {
    backgroundColor: tooltipBg,
    titleColor: tooltipText,
    bodyColor: tooltipText,
    borderColor: tooltipBorder,
    borderWidth: 1,
    padding: 9,
    cornerRadius: 6,
    boxPadding: 5,
    boxWidth: 8,
    boxHeight: 8,
    titleFont: { size: 11, weight: '600' },
    bodyFont: { size: 11 },
  };

  const isCompare = props.mode === 'compare';
  const xScale = isCompare
    ? {
        type: 'linear',
        min: 0,
        border: { color: gridColor },
        grid: { color: gridColor },
        ticks: {
          color: tickColor,
          font: { size: 11 },
          stepSize: 24,
          callback: (val) => `${val}h`,
        },
        title: {
          display: true,
          text: t('player.compareHoursLabel'),
          color: tickColor,
          font: { size: 11, weight: '500' },
        },
      }
    : {
        type: 'time',
        min: props.xMin ?? undefined,
        max: props.xMax ?? undefined,
        adapters: { date: { locale: chartDateLocale.value } },
        time: {
          tooltipFormat: 'MM/dd HH:mm',
          displayFormats: { hour: 'MM/dd HH:mm', day: 'MM/dd' },
        },
        border: { color: gridColor },
        grid: { color: gridColor },
        ticks: { color: tickColor, font: { size: 11 }, maxRotation: 0, autoSkipPadding: 14 },
      };

  chart = new Chart(canvasRef.value.getContext('2d'), {
    type: 'line',
    data: { datasets: built },
    options: {
      maintainAspectRatio: false,
      responsive: true,
      animation: false,
      interaction: { mode: 'nearest', axis: 'x', intersect: false },
      plugins: {
        legend: {
          position: 'top',
          align: 'start',
          labels: { boxWidth: 14, boxHeight: 2, padding: 12, font: { size: 11 }, color: labelColor },
        },
        tooltip: {
          ...tooltipOpts,
          callbacks: isCompare
            ? {
                title: (items) => {
                  const x = items?.[0]?.parsed?.x;
                  return typeof x === 'number' ? `+${x.toFixed(1)}h` : '';
                },
                label: (ctx) => `${ctx.dataset.label}: ${Math.round(ctx.parsed.y).toLocaleString()} PT`,
              }
            : {
                label: (ctx) => `${ctx.dataset.label}: ${Math.round(ctx.parsed.y).toLocaleString()} PT`,
              },
        },
      },
      scales: {
        x: xScale,
        y: {
          min: 0,
          border: { display: false },
          grid: { color: gridColor },
          ticks: {
            color: tickColor,
            font: { size: 11 },
            callback: (val) => {
              if (val >= 1000000) return `${(val / 1000000).toFixed(1)}M`;
              if (val >= 1000) return `${Math.round(val / 1000)}K`;
              return val;
            },
          },
        },
      },
    },
  });
}

onMounted(renderChart);
watch(
  [() => props.datasets, () => props.mode, () => props.xMin, () => props.xMax, isDark, locale],
  renderChart,
  { flush: 'post' },
);
onBeforeUnmount(() => {
  chart?.destroy();
  chart = null;
});
</script>
