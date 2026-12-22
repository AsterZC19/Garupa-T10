<template>
  <form @submit.prevent="performSearch" class="flex items-center gap-2">
    <div class="relative flex-1 min-w-0">
      <svg
        aria-hidden="true"
        class="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-md-on-surface-variant"
        fill="none"
        viewBox="0 0 24 24"
        stroke="currentColor"
        stroke-width="1.65"
      >
        <path stroke-linecap="round" stroke-linejoin="round" d="m21 21-4.35-4.35M10.5 18a7.5 7.5 0 1 1 0-15 7.5 7.5 0 0 1 0 15Z" />
      </svg>
      <input
        :value="modelValue"
        @input="$emit('update:modelValue', $event.target.value)"
        inputmode="numeric"
        class="md-input w-full !pl-9 !pr-3 font-mono tabular-nums"
        :placeholder="t('player.inputPlaceholder')"
      />
    </div>
    <button
      type="submit"
      class="md-filled-button shrink-0"
    >
      {{ t('player.searchBtn') }}
    </button>
  </form>
</template>

<script setup>
import { useI18n } from '../i18n.js';

const { t } = useI18n();

// Support v-model
defineProps(['modelValue']);
const emit = defineEmits(['update:modelValue', 'search']);

const performSearch = () => {
  // Emit search event without payload, parent has the value via v-model
  emit('search');
};
</script>
