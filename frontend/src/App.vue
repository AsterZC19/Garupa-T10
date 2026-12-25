<template>
  <div id="app-container" class="flex min-h-screen md-surface-container">
    <Sidebar :is-open="sidebarOpen" @close="sidebarOpen = false" />

    <!-- Backdrop -->
    <transition name="backdrop-fade">
      <div
        v-if="sidebarOpen"
        @click="sidebarOpen = false"
        class="fixed inset-0 bg-slate-950/35 dark:bg-black/65 backdrop-blur-[1px] z-30 sm:hidden"
      ></div>
    </transition>

    <div
      class="flex-1 flex flex-col transition-[margin] duration-200 min-w-0"
      :class="{ 'sm:ml-56': sidebarOpen }"
    >
      <header class="sticky top-0 z-20 bg-md-surface/85 backdrop-blur-md border-b md-divider">
        <div class="mx-auto px-3 sm:px-5">
          <div class="flex items-center h-14 gap-2">
            <button
              @click="sidebarOpen = !sidebarOpen"
              :aria-label="t('app.toggleNav')"
              class="md-icon-button"
            >
              <svg xmlns="http://www.w3.org/2000/svg" class="h-[18px] w-[18px]" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65">
                <path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>

            <router-link to="/" class="flex items-center gap-2 group min-w-0">
              <h1 class="text-base sm:text-[1.0625rem] font-semibold tracking-tight text-md-on-surface group-hover:text-md-primary transition-colors truncate">
                {{ t('app.title') }}
              </h1>
            </router-link>

            <div class="ml-auto flex items-center gap-1">
              <LanguageSwitcher />
              <ThemeToggle />
            </div>
          </div>
        </div>
      </header>

      <main class="flex-1">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" />
          </transition>
        </router-view>
      </main>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue';
import Sidebar from './components/common/Sidebar.vue';
import ThemeToggle from './components/common/ThemeToggle.vue';
import LanguageSwitcher from './components/common/LanguageSwitcher.vue';
import { useI18n } from './i18n.js';

const { t } = useI18n();
const sidebarOpen = ref(false);
</script>

<style>
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.16s ease;
}

.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}

.backdrop-fade-enter-active,
.backdrop-fade-leave-active {
  transition: opacity 0.18s ease;
}

.backdrop-fade-enter-from,
.backdrop-fade-leave-to {
  opacity: 0;
}
</style>
