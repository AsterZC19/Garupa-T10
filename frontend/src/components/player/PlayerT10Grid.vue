<template>
  <div>
    <!-- Event T10 -->
    <div>
      <div class="flex items-baseline gap-2 mb-3.5">
        <h3 class="md-section-title">{{ t('player.t10Records') }}</h3>
        <span v-if="records.length > 0" class="text-[13px] font-normal text-md-on-surface-variant tabular-nums">
          {{ records.length }}
        </span>
      </div>

      <div v-if="records.length > 0" :class="gridClass">
        <router-link
          v-for="degree in records"
          :key="degree.event_id"
          :to="'/' + degree.event_id"
          class="group py-2 px-1.5 rounded-control hover:bg-md-surface-high transition-colors flex flex-col items-center gap-1.5 min-w-0"
        >
          <div class="w-full flex items-baseline justify-between gap-1 px-0.5 text-[12.5px] tabular-nums leading-none">
            <span class="font-medium text-md-on-surface-variant group-hover:text-md-primary truncate transition-colors">
              {{ t('player.eventNum', { id: degree.event_id }) }}
            </span>
            <span class="font-semibold text-md-on-surface shrink-0">
              #{{ degree.rank }}
            </span>
          </div>

          <div class="w-full min-h-6 flex justify-center items-center overflow-visible">
            <DegreeDisplay
              :rank="Number(degree.rank)"
              :event_id="String(degree.event_id)"
              :displayWidth="104"
            />
          </div>
        </router-link>
      </div>

      <div v-else class="py-3">
        <p class="text-md-on-surface-variant text-[13px]">{{ t('player.noT10Records') }}</p>
      </div>
    </div>

    <!-- Song T10 -->
    <div class="mt-6 pt-5 border-t border-[var(--md-sys-color-border-subtle)]">
      <div class="flex items-baseline gap-2 mb-3.5">
        <h3 class="md-section-title">{{ t('player.songRankingRecords') }}</h3>
        <span v-if="songRecords.length > 0" class="text-[13px] font-normal text-md-on-surface-variant tabular-nums">
          {{ songRecords.length }}
        </span>
      </div>

      <div v-if="songRecords.length > 0" :class="gridClass">
        <router-link
          v-for="rec in songRecords"
          :key="`${rec.event_id}-${rec.music_id}`"
          :to="'/' + rec.event_id"
          class="group py-2 px-1.5 rounded-control hover:bg-md-surface-high transition-colors flex flex-col items-center gap-1 min-w-0"
        >
          <div class="w-full flex items-baseline justify-between gap-1 px-0.5 text-[12.5px] tabular-nums leading-none">
            <span class="font-medium text-md-on-surface-variant group-hover:text-md-primary truncate transition-colors">
              {{ t('player.eventNum', { id: rec.event_id }) }}
            </span>
            <span class="font-semibold text-md-on-surface shrink-0">
              #{{ rec.rank }}
            </span>
          </div>

          <p
            class="w-full text-[12.5px] font-medium text-md-on-surface truncate px-0.5 text-center leading-tight"
            :title="songTitle(rec)"
          >
            {{ songTitle(rec) }}
          </p>

          <p v-if="typeof rec.score === 'number'" class="text-[12.5px] text-md-pt font-semibold tabular-nums leading-none">
            {{ rec.score.toLocaleString() }}
          </p>

          <div
            v-if="rec.degree_id && allDegreesData"
            class="w-full min-h-6 flex justify-center items-center overflow-visible mt-0.5"
          >
            <DegreeDisplay
              :degree-id="Number(rec.degree_id)"
              :all-degrees-data="allDegreesData"
              :displayWidth="104"
            />
          </div>
        </router-link>
      </div>

      <div v-else class="py-3">
        <p class="text-md-on-surface-variant text-[13px]">{{ t('player.noSongT10Records') }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import DegreeDisplay from './DegreeDisplay.vue';
import { useI18n } from '../../i18n.js';

const { t } = useI18n();

defineProps({
  records: { type: Array, default: () => [] },
  songRecords: { type: Array, default: () => [] },
  allDegreesData: { type: Object, default: null },
  gridClass: { type: String, default: 'grid grid-cols-2 md:grid-cols-3 lg:grid-cols-3 gap-2' },
});

function songTitle(rec) {
  if (!rec) return '';
  if (rec.is_medley_aggregate || rec.music_id === -1) {
    return t('songTable.medleyAggregate');
  }
  return rec.music_title || t('songTable.songLabel', { id: rec.music_id });
}
</script>
