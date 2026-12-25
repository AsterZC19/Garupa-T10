<template>
  <div class="p-4 sm:p-6 max-w-2xl mx-auto mt-6">
    <div class="md-elevated-card px-8 py-12 sm:py-16 text-center">
      <div class="text-6xl sm:text-7xl font-bold mb-4 bg-clip-text text-transparent bg-gradient-to-r from-slate-800 via-slate-600 to-slate-500 dark:from-slate-100 dark:via-slate-300 dark:to-slate-400">
        404
      </div>
      <h1 class="text-lg font-semibold text-md-on-surface mb-1.5">{{ t('notFound.title') }}</h1>
      <p class="text-sm text-md-on-surface-variant mb-7">
        {{ t('notFound.description') }}
      </p>
      <router-link to="/" class="md-filled-button no-underline">
        <svg xmlns="http://www.w3.org/2000/svg" class="h-4 w-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75">
          <path stroke-linecap="round" stroke-linejoin="round" d="M3 12l9-9 9 9M5 10v10a1 1 0 001 1h3a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1h3a1 1 0 001-1V10" />
        </svg>
        {{ t('notFound.backHome') }}
      </router-link>
    </div>
  </div>
</template>

<script setup>
import { useI18n } from '../i18n.js';

const { t } = useI18n();
</script>
