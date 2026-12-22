<template>
  <div>
    <!-- 独立模式才显示更新时间与外框卡片；embedded 模式无缝嵌入父级卡片 -->
    <div v-if="!embedded" class="mb-2 text-right text-[11px] tabular-nums text-md-on-surface-variant">
      {{ t('table.updatedAt', { time: latestUpdateTime }) }}
    </div>

    <!-- 加载中 -->
    <div v-if="loading" :class="embedded ? 'p-10 text-center text-sm text-md-on-surface-variant' : 'md-elevated-card p-10 text-center text-sm text-md-on-surface-variant'">
      <span class="animate-pulse">{{ t('common.loading') }}</span>
    </div>

    <!-- 空状态 -->
    <div v-else-if="!entries || entries.length === 0" :class="embedded ? 'p-10 text-center text-md-on-surface-variant text-sm' : 'md-elevated-card p-10 text-center text-md-on-surface-variant text-sm'">
      {{ t('songTable.noData') }}
    </div>

    <!-- 歌榜 T10 表格 -->
    <div v-else :class="embedded ? 'overflow-hidden' : 'md-elevated-card overflow-hidden'">
      <div class="overflow-x-auto">
        <table class="min-w-full text-[13px] border-collapse">
          <thead>
            <tr class="md-table-head">
              <th class="px-3 py-2.5 text-center whitespace-nowrap w-14">{{ t('table.rank') }}</th>
              <th class="px-2.5 py-2.5 text-center whitespace-nowrap">{{ t('table.uid') }}</th>
              <th class="px-3 py-2.5 text-center whitespace-nowrap">{{ t('table.name') }}</th>
              <th class="px-3 py-2.5 text-center whitespace-nowrap">{{ t('songTable.score') }}</th>
              <th class="px-3 py-2.5 text-center whitespace-nowrap">{{ t('songTable.scoreGap') }}</th>
              <th class="px-3 py-2.5 text-center whitespace-nowrap">{{ t('table.signature') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="(p, idx) in entries"
              :key="`${p.rank ?? idx}-${p.uid ?? idx}`"
              class="hover:bg-md-surface-low transition-colors"
              :style="idx < entries.length - 1 ? 'border-bottom: 1px solid var(--md-sys-color-border-subtle);' : undefined"
            >
              <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums text-[13px] font-medium text-md-on-surface-variant">
                {{ p.rank || (idx + 1) }}
              </td>
              <td class="px-2.5 py-3 text-center whitespace-nowrap font-mono text-xs tabular-nums">
                <router-link v-if="p.uid" :to="`/player/${p.uid}`" class="text-md-primary hover:underline underline-offset-2">
                  {{ p.uid }}
                </router-link>
                <span v-else class="text-md-on-surface-variant">—</span>
              </td>
              <td class="px-3 py-3 text-center whitespace-nowrap font-medium text-md-on-surface max-w-[200px] truncate" :title="p.name || ''">
                {{ p.name || '-' }}
              </td>
              <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums">
                <span class="text-[15px] font-semibold text-md-pt leading-tight">
                  {{ typeof p.score === 'number' ? p.score.toLocaleString() : (p.score ?? '-') }}
                </span>
              </td>
              <td class="px-3 py-3 text-center whitespace-nowrap tabular-nums text-[13px] text-md-on-surface-variant">
                {{ formatGap(idx) }}
              </td>
              <td class="px-3 py-3 text-center whitespace-nowrap text-xs text-md-on-surface-variant max-w-[280px] truncate" :title="p.introduction || ''">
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
import { formatTs } from '../utils.js';
import { useI18n } from '../i18n.js';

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
