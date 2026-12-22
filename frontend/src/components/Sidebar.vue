<template>
  <!-- 导航抽屉 -->
  <aside
    class="md-sidebar-surface w-56 min-h-full fixed top-0 left-0 h-full z-40 border-r md-divider flex flex-col transform transition-transform duration-200 ease-out"
    :class="{ '-translate-x-full': !isOpen }"
  >
    <!-- 抽屉头部：与顶栏等高，底部分隔线对齐 -->
    <div class="flex items-center px-4 h-14 border-b md-divider flex-shrink-0">
      <div class="leading-tight min-w-0">
        <div class="font-semibold tracking-tight text-md-on-surface text-sm">Garupa T10</div>
        <div class="text-[11px] text-md-on-surface-variant truncate">{{ t('app.title') }}</div>
      </div>
    </div>

    <nav class="p-2.5 flex-1 overflow-y-auto">
      <ul class="space-y-0.5">
        <li>
          <router-link to="/" @click="close" class="md-nav-item">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-[17px] w-[17px] flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65">
              <path stroke-linecap="round" stroke-linejoin="round" d="M3 12l9-9 9 9M5 10v10a1 1 0 001 1h3a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1h3a1 1 0 001-1V10" />
            </svg>
            <span class="truncate">{{ t('nav.events') }}</span>
          </router-link>
        </li>
        <li>
          <router-link to="/monthly" @click="close" class="md-nav-item">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-[17px] w-[17px] flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65">
              <path stroke-linecap="round" stroke-linejoin="round" d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
            </svg>
            <span class="truncate">{{ t('nav.monthly') }}</span>
          </router-link>
        </li>
        <li>
          <router-link to="/player" @click="close" class="md-nav-item">
            <svg xmlns="http://www.w3.org/2000/svg" class="h-[17px] w-[17px] flex-shrink-0" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65">
              <path stroke-linecap="round" stroke-linejoin="round" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
            </svg>
            <span class="truncate">{{ t('nav.playerSearch') }}</span>
          </router-link>
        </li>
      </ul>
    </nav>
  </aside>
</template>

<script setup>
import { useI18n } from '../i18n.js';

const { t } = useI18n();

const props = defineProps({
  isOpen: Boolean
});

const emit = defineEmits(['close']);

const close = () => {
  emit('close');
}
</script>
