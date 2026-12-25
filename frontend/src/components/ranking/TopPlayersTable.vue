<template>
  <div>
    <div v-if="!embedded" class="mb-2 text-right text-xs font-medium tabular-nums text-md-on-surface-variant">
      {{ t('table.updatedAt', { time: latestUpdateTime }) }}
    </div>

    <div :class="embedded ? 'overflow-hidden' : 'md-elevated-card overflow-hidden'">
      <div class="overflow-x-auto">
        <table class="min-w-full text-[14.5px] border-collapse">
          <thead>
            <tr class="md-table-head">
              <th class="px-3 py-3 text-center whitespace-nowrap w-14">{{ t('table.rank') }}</th>
              <th class="px-2.5 py-3 text-center whitespace-nowrap">{{ t('table.uid') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('table.name') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('table.pt') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('table.gap') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('table.hourlySpeed') }}</th>
              <th class="px-2.5 py-3 text-center whitespace-nowrap">{{ t('table.speedRank') }}</th>
              <th class="px-2.5 py-3 text-center whitespace-nowrap">{{ t('table.runCount') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('table.avgPt') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('table.signature') }}</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="(p, idx) in rows" :key="p.uid">
              <!-- Player row -->
              <tr class="hover:bg-md-surface-high/60 transition-colors">
                <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums text-[15px] font-bold text-md-on-surface">
                  {{ p.rank || (idx + 1) }}
                </td>
                <td class="px-2.5 py-3 text-center whitespace-nowrap font-mono text-[13.5px] font-semibold tabular-nums">
                  <router-link v-if="p.uid" :to="`/player/${p.uid}`" class="text-md-primary hover:underline underline-offset-2">
                    {{ p.uid }}
                  </router-link>
                  <span v-else class="text-md-on-surface-variant">—</span>
                </td>
                <td class="px-3 py-3 text-center whitespace-nowrap text-[15px] font-semibold text-md-on-surface max-w-[200px] truncate" :title="p.name">
                  {{ p.name }}
                </td>
                <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums">
                  <div class="text-[16.5px] font-bold text-md-pt leading-tight">
                    {{ typeof p.pt === 'number' ? p.pt.toLocaleString() : p.pt }}
                  </div>
                  <div
                    v-if="typeof p.ptIncrease === 'number'"
                    class="mt-0.5 text-[12.5px] font-semibold leading-none"
                    :class="p.ptIncrease > 0 ? 'text-md-increment' : p.ptIncrease < 0 ? 'text-md-decrement' : 'text-md-on-surface-variant'"
                  >
                    {{ p.ptIncrease > 0 ? `+${p.ptIncrease.toLocaleString()}` : p.ptIncrease < 0 ? p.ptIncrease.toLocaleString() : '+0' }}
                  </div>
                </td>
                <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums text-[14px] font-medium text-md-on-surface-variant">
                  {{ idx > 0 && typeof (rows[idx - 1].pt - p.pt) === 'number'
                      ? `-${(rows[idx - 1].pt - p.pt).toLocaleString()}`
                      : '—' }}
                </td>
                <td
                  class="px-3 py-3 text-center whitespace-nowrap tabular-nums text-[15px]"
                  :class="p.hourly_speed > 0 ? 'font-bold text-md-increment' : 'font-medium text-md-on-surface-variant'"
                >
                  {{ typeof p.hourly_speed === 'number' && p.hourly_speed > 0 ? `+${p.hourly_speed.toLocaleString()}` : (typeof p.hourly_speed === 'number' ? p.hourly_speed.toLocaleString() : p.hourly_speed) }}
                </td>
                <td class="px-2.5 py-3 text-center whitespace-nowrap tabular-nums text-[14.5px] font-medium text-md-on-surface">
                  {{ p.hourly_speed > 0 ? p.speed_rank : '—' }}
                </td>
                <td class="px-2.5 py-3 text-center whitespace-nowrap tabular-nums text-[14.5px] font-medium text-md-on-surface">{{ p.run_count }}</td>
                <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums text-[14.5px] font-medium text-md-on-surface">{{ p.average_pt }}</td>
                <td class="px-3 py-3 text-center whitespace-nowrap text-[13.5px] font-medium text-md-on-surface-variant max-w-[250px] truncate" :title="p.signature">
                  {{ p.signature }}
                </td>
              </tr>

              <!-- Heatmap row -->
              <tr
                class="bg-md-surface-low"
                :class="{ 'border-b border-md-outline-variant': idx < rows.length - 1 }"
              >
                <td :colspan="10" class="px-3.5 py-1.5">
                  <Heatmap
                    v-if="p.heatmap"
                    :counts="p.heatmap.counts"
                    :ref-ts="heatmapRefTs"
                    :global-max="heatmapGlobalMax"
                  />
                  <div v-else class="text-center text-xs text-md-on-surface-variant py-0.5">{{ t('table.noHeatmap') }}</div>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue';
import Heatmap from './Heatmap.vue';
import { formatTs } from '../../utils.js';
import { useI18n } from '../../i18n.js';

const { t } = useI18n();

const props = defineProps({
  players: Array,
  // { ref_ts, global_max, players: { uid: { counts } } }
  heatmapData: { type: Object, default: () => ({ ref_ts: null, global_max: 0, players: {} }) },
  embedded: { type: Boolean, default: false },
})

const latestUpdateTime = computed(() => {
  const timestamps = (props.players || [])
    .map(player => player.score_updated_at)
    .filter(timestamp => typeof timestamp === 'number')
  if (!timestamps.length) return '-'
  return formatTs(Math.max(...timestamps))
})

const rows = computed(() =>
  (props.players || []).map(p => ({
    ...p,
    heatmap: props.heatmapData?.players?.[p.uid] || null,
  }))
)

const heatmapRefTs = computed(() => props.heatmapData?.ref_ts ?? null)
const heatmapGlobalMax = computed(() => props.heatmapData?.global_max || 0)
</script>
