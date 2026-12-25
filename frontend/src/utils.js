import { dateLocaleTag } from './i18n.js';

export function formatTs(ms, format = 'full') {
  if (!ms) return '-';
  const date = new Date(ms);

  if (format === 'time') {
    const hours = date.getHours().toString().padStart(2, '0');
    const minutes = date.getMinutes().toString().padStart(2, '0');
    return `${hours}:${minutes}`;
  }

  return date.toLocaleString(dateLocaleTag.value);
}

// Heatmap palette
const HEAT_FG_LIGHT = '#1E293B';
const HEAT_FG_DARK = '#E2E8F0';

const HEAT_EMPTY_LIGHT = { bg: '#F1F5F9', fg: HEAT_FG_LIGHT };
const HEAT_EMPTY_DARK = { bg: '#181D26', fg: HEAT_FG_DARK };

const HEAT_STOPS_LIGHT = [
  [0.0, 220, 229, 242], // #DCE5F2
  [0.35, 194, 209, 229], // #C2D1E5
  [0.70, 163, 185, 214], // #A3B9D6
  [1.0, 134, 163, 199], // #86A3C7
];

const HEAT_STOPS_DARK = [
  [0.0, 35, 47, 66],    // #232F42
  [0.35, 44, 63, 89],   // #2C3F59
  [0.70, 53, 80, 115],  // #355073
  [1.0, 64, 98, 142],   // #40628E
];

export function heatColor(intensity, dark = false) {
  if (!(intensity > 0)) {
    return dark ? HEAT_EMPTY_DARK : HEAT_EMPTY_LIGHT;
  }
  const stops = dark ? HEAT_STOPS_DARK : HEAT_STOPS_LIGHT;
  const raw = Math.max(0, Math.min(1, intensity));
  // remap (0, 1] -> [0.12, 1]
  const t = 0.12 + 0.88 * raw;
  let i = 0;
  while (i < stops.length - 2 && t > stops[i + 1][0]) i++;
  const [t0, r0, g0, b0] = stops[i];
  const [t1, r1, g1, b1] = stops[i + 1];
  const f = t1 === t0 ? 0 : (t - t0) / (t1 - t0);
  const r = Math.round(r0 + (r1 - r0) * f);
  const g = Math.round(g0 + (g1 - g0) * f);
  const b = Math.round(b0 + (b1 - b0) * f);
  return {
    bg: `rgb(${r}, ${g}, ${b})`,
    fg: dark ? HEAT_FG_DARK : HEAT_FG_LIGHT,
  };
}
