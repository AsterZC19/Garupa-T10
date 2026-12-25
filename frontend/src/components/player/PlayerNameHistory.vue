<template>
  <button
    ref="trigger"
    type="button"
    :title="t('player.nameHistory')"
    :aria-label="t('player.viewNameHistory')"
    aria-haspopup="dialog"
    :aria-expanded="isOpen"
    :aria-controls="popupId"
    class="md-icon-button !h-7 !w-7 shrink-0"
    @click="toggle"
  >
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" class="h-4 w-4">
      <path d="M3 11a9 9 0 1 1 2.6 7M3 5v6h6" stroke-linecap="round" stroke-linejoin="round" />
      <path d="M12 7v5l3 2" stroke-linecap="round" stroke-linejoin="round" />
    </svg>
  </button>
  <div
    :id="popupId"
    ref="popup"
    popover="auto"
    role="dialog"
    :aria-labelledby="popupId + '-title'"
    :style="position"
    class="fixed m-0 box-border rounded-card border border-md-outline-variant dark:border-md-outline bg-md-surface-popover p-3.5 text-left text-md-on-surface shadow-md-elevation-2"
    @toggle="isOpen = $event.newState === 'open'"
  >
    <div class="flex items-center justify-between gap-3 pb-2 mb-2 border-b border-[var(--md-sys-color-border-subtle)]">
      <h3 :id="popupId + '-title'" class="text-[13px] font-semibold text-md-on-surface tracking-tight">{{ t('player.nameHistory') }}</h3>
      <button type="button" :aria-label="t('player.closeNameHistory')" class="md-icon-button !h-6 !w-6 shrink-0" @click="close">
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" class="h-3.5 w-3.5"><path d="m6 6 12 12M18 6 6 18" stroke-linecap="round" /></svg>
      </button>
    </div>
    <ul v-if="entries?.length" class="max-h-[min(20rem,calc(100dvh-10rem))] overflow-y-auto overscroll-contain divide-y divide-[var(--md-sys-color-border-subtle)]">
      <li v-for="entry in entries" :key="entry.id" class="py-2 first:pt-0.5 last:pb-0.5">
        <p class="whitespace-pre-wrap break-all text-[14px] font-medium leading-snug text-md-on-surface">{{ entry.name }}</p>
        <time :datetime="new Date(entry.first_seen).toISOString()" class="mt-0.5 block text-[12px] font-mono leading-4 tabular-nums text-md-on-surface-variant">{{ new Date(entry.first_seen).toLocaleString(dateLocaleTag, { hour12: false }) }}</time>
      </li>
    </ul>
    <p v-else class="py-1 text-[13px] text-md-on-surface-variant">{{ t('player.noNameHistory') }}</p>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, onBeforeUnmount } from 'vue';
import { useI18n } from '../../i18n.js';

const { t, dateLocaleTag } = useI18n();

const props = defineProps(['uid', 'entries', 'anchor']);
const popupId = computed(() => 'player-name-history-' + props.uid);
const trigger = ref(null);
const popup = ref(null);
const isOpen = ref(false);
const position = ref({});

function close() {
  popup.value?.hidePopover();
}

async function updatePosition() {
  const anchor = (props.anchor || trigger.value).getBoundingClientRect();
  const width = Math.min(360, window.innerWidth - 32);
  position.value = {
    width: width + 'px',
    left: Math.max(16, Math.min(anchor.left + (anchor.width - width) / 2, window.innerWidth - width - 16)) + 'px',
    top: '16px',
    maxHeight: 'calc(100dvh - 32px)',
    overflowY: 'auto',
  };
  await nextTick();
  const height = popup.value?.getBoundingClientRect().height || 0;
  const below = anchor.bottom + 8;
  const above = anchor.top - height - 8;
  position.value.top = Math.max(16, Math.min(
    below + height <= window.innerHeight - 16 ? below : above,
    window.innerHeight - height - 16,
  )) + 'px';
}

async function toggle() {
  if (popup.value.matches(':popover-open')) {
    close();
    return;
  }
  popup.value.showPopover();
  await updatePosition();
}

function handleResize() {
  if (popup.value?.matches(':popover-open')) updatePosition();
}

onMounted(() => {
  window.addEventListener('resize', handleResize);
  window.addEventListener('scroll', close);
});
onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize);
  window.removeEventListener('scroll', close);
});
</script>
