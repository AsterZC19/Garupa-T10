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
import { isDark } from '../../theme.js';
import { useI18n } from '../../i18n.js';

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

const lightPalette = ['#0E7490', '#C83E6B', '#2563EB', '#C2410C', '#7C3AED', '#047857'];
const darkPalette = ['#22D3EE', '#FB7185', '#60A5FA', '#FB923C', '#A78BFA', '#34D399'];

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
  const surfaceColor = cssVar('--md-sys-color-surface') || (isDark.value ? '#161a22' : '#ffffff');
  let mainIdx = 0;
  return props.datasets.map((ds) => {
    const isRef = Boolean(ds.isRef);
    const color = isRef
      ? (ds.refRole === 'top1'
          ? (isDark.value ? '#f59e0b' : '#b45309')
          : (isDark.value ? '#94a3b8' : '#64748b'))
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
      pointHoverBorderColor: surfaceColor,
      pointHoverBorderWidth: 2,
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

  const gridColor = cssVar('--chart-grid') || (isDark.value ? 'rgba(226, 232, 240, 0.08)' : 'rgba(15, 23, 42, 0.07)');
  const tickColor = cssVar('--chart-axis') || cssVar('--md-sys-color-on-surface-variant') || (isDark.value ? '#94a3b8' : '#5b6472');
  const labelColor = cssVar('--md-sys-color-on-surface') || (isDark.value ? '#e5e7eb' : '#0f172a');
  const tooltipBg = cssVar('--chart-tooltip-bg') || cssVar('--md-sys-color-surface-popover') || (isDark.value ? '#1f2532' : '#ffffff');
  const tooltipBorder = cssVar('--chart-tooltip-border') || cssVar('--md-sys-color-outline-variant') || gridColor;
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
    multiKeyBackground: 'transparent',
    titleFont: { size: 12.5, weight: '600' },
    bodyFont: { size: 12.5 },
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
          font: { size: 12 },
          stepSize: 24,
          callback: (val) => `${val}h`,
        },
        title: {
          display: true,
          text: t('player.compareHoursLabel'),
          color: tickColor,
          font: { size: 12, weight: '500' },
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
        ticks: { color: tickColor, font: { size: 12 }, maxRotation: 0, autoSkipPadding: 14 },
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
          labels: {
            boxWidth: 10,
            boxHeight: 10,
            useBorderRadius: true,
            borderRadius: 2,
            padding: 12,
            font: { size: 12 },
            color: labelColor,
          },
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
            font: { size: 12 },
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
