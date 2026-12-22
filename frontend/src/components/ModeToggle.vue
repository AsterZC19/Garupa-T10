<template>
  <!-- 活动榜 / 月榜 切换（复用全局 .md-segmented 样式） -->
  <div class="md-segmented" role="tablist">
    <button
      v-for="opt in options"
      :key="opt.value"
      type="button"
      role="tab"
      :aria-selected="modelValue === opt.value"
      class="md-segmented-btn"
      :class="{ 'is-active': modelValue === opt.value }"
      @click="select(opt.value)"
    >
      {{ opt.label }}
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useI18n } from '../i18n.js'

const { t } = useI18n()

const props = defineProps({
  modelValue: { type: String, default: 'event' },   // 'event' | 'monthly'
})

const emit = defineEmits(['update:modelValue'])

const options = computed(() => [
  { value: 'event', label: t('mode.event') },
  { value: 'monthly', label: t('mode.monthly') },
])

function select(value) {
  if (value !== props.modelValue) {
    emit('update:modelValue', value)
  }
}
</script>
