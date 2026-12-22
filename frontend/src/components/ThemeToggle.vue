<template>
  <button
    type="button"
    @click="toggleTheme"
    :title="buttonTitle"
    :aria-label="buttonTitle"
    class="md-icon-button focus:outline-none"
  >
    <!-- 日间模式图标（太阳） -->
    <svg
      v-if="!isDark"
      xmlns="http://www.w3.org/2000/svg"
      class="h-[18px] w-[18px]"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="1.65"
    >
      <circle cx="12" cy="12" r="4" />
      <path
        stroke-linecap="round"
        stroke-linejoin="round"
        d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41m11.32-11.32l1.41-1.41"
      />
    </svg>

    <!-- 夜间模式图标（月亮） -->
    <svg
      v-else
      xmlns="http://www.w3.org/2000/svg"
      class="h-[18px] w-[18px]"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      stroke-width="1.65"
    >
      <path
        stroke-linecap="round"
        stroke-linejoin="round"
        d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z"
      />
    </svg>
  </button>
</template>

<script setup>
import { computed } from 'vue'
import { useTheme } from '../theme.js'
import { useI18n } from '../i18n.js'

const { themeMode, isDark, toggleTheme } = useTheme()
const { t } = useI18n()

const buttonTitle = computed(() => {
  const modeLabel = isDark.value ? t('theme.dark') : t('theme.light')
  const autoSuffix = themeMode.value === 'system' ? t('theme.systemSuffix') : ''
  const nextLabel = isDark.value ? t('theme.light') : t('theme.dark')
  return t('theme.toggleTitle', { current: modeLabel, suffix: autoSuffix, next: nextLabel })
})
</script>
