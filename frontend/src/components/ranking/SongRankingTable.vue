<template>
  <div>
    <div v-if="!embedded" class="mb-2 text-right text-xs font-medium tabular-nums text-md-on-surface-variant">
      {{ t('table.updatedAt', { time: latestUpdateTime }) }}
    </div>

    <div v-if="loading" :class="embedded ? 'p-10 text-center text-[15px] text-md-on-surface-variant' : 'md-elevated-card p-10 text-center text-[15px] text-md-on-surface-variant'">
      <span class="animate-pulse">{{ t('common.loading') }}</span>
    </div>

    <div v-else-if="!entries || entries.length === 0" :class="embedded ? 'p-10 text-center text-md-on-surface-variant text-[15px]' : 'md-elevated-card p-10 text-center text-md-on-surface-variant text-[15px]'">
      {{ t('songTable.noData') }}
    </div>

    <div v-else :class="embedded ? 'overflow-hidden' : 'md-elevated-card overflow-hidden'">
      <div class="overflow-x-auto">
        <table class="min-w-full text-[14.5px] border-collapse">
          <thead>
            <tr class="md-table-head">
              <th class="px-3 py-3 text-center whitespace-nowrap w-14">{{ t('table.rank') }}</th>
              <th class="px-2.5 py-3 text-center whitespace-nowrap">{{ t('table.uid') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('table.name') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('songTable.score') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('songTable.scoreGap') }}</th>
              <th class="px-3 py-3 text-center whitespace-nowrap">{{ t('table.signature') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(p, idx) in entries"
              :key="`${p.rank ?? idx}-${p.uid ?? idx}`"
              class="hover:bg-md-surface-high/60 transition-colors"
              :style="idx < entries.length - 1 ? 'border-bottom: 1px solid var(--md-sys-color-border-subtle);' : undefined"
            >
              <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums text-[15px] font-bold text-md-on-surface">
                {{ p.rank || (idx + 1) }}
              </td>
              <td class="px-2.5 py-3 text-center whitespace-nowrap font-mono text-[13.5px] font-semibold tabular-nums">
                <router-link v-if="p.uid" :to="`/player/${p.uid}`" class="text-md-primary hover:underline underline-offset-2">
                  {{ p.uid }}
                </router-link>
                <span v-else class="text-md-on-surface-variant">—</span>
              </td>
              <td class="px-3 py-3 text-center whitespace-nowrap text-[15px] font-semibold text-md-on-surface max-w-[200px] truncate" :title="p.name || ''">
                {{ p.name || '-' }}
              </td>
              <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums">
                <span class="text-[16px] font-bold text-md-pt leading-tight">
                  {{ typeof p.score === 'number' ? p.score.toLocaleString() : (p.score ?? '-') }}
                </span>
              </td>
              <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums text-[14px] font-medium text-md-on-surface-variant">
                {{ formatGap(idx) }}
              </td>
              <td class="px-3 py-3 text-center whitespace-nowrap text-[13.5px] font-medium text-md-on-surface-variant max-w-[280px] truncate" :title="p.introduction || ''">
                {{ p.introduction || '' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue';
import { formatTs } from '../../utils.js';
import { useI18n } from '../../i18n.js';

const { t } = useI18n();

const props = defineProps({
  entries: { type: Array, default: () => [] },
  updatedAt: { type: Number, default: null },
  loading: { type: Boolean, default: false },
  embedded: { type: Boolean, default: false },
});

const latestUpdateTime = computed(() => {
  if (typeof props.updatedAt === 'number' && props.updatedAt > 0) {
    return formatTs(props.updatedAt);
  }
  return '-';
});

function formatGap(idx) {
  if (idx <= 0) return '—';
  const prev = props.entries[idx - 1];
  const curr = props.entries[idx];
  if (typeof prev?.score === 'number' && typeof curr?.score === 'number') {
    return `-${(prev.score - curr.score).toLocaleString()}`;
  }
  return '—';
}
</script>
