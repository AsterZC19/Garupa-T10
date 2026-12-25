<template>
  <div class="relative inline-flex items-center">
    <select v-model="value" class="md-input hour-select appearance-none cursor-pointer tabular-nums pr-8">
      <option v-for="h in hours" :key="h.value" :value="h.value">
        {{ h.label }}
      </option>
    </select>
    <svg
      class="pointer-events-none absolute right-2.5 h-4 w-4 text-md-on-surface-variant"
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="2"
      stroke-linecap="round"
      stroke-linejoin="round"
      aria-hidden="true"
    >
      <path d="M6 9l6 6 6-6" />
    </svg>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  hours: Array,
  modelValue: [String, Number]
})

const emit = defineEmits(['update:modelValue'])

const value = computed({
  get() {
    return props.modelValue
  },
  set(value) {
    emit('update:modelValue', value)
  }
})
</script>

<style scoped>
.hour-select option {
  background-color: var(--md-sys-color-surface-popover);
  color: var(--md-sys-color-on-surface);
}
</style>