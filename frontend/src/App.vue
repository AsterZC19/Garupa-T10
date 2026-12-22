<template>
  <div id="app-container" class="flex min-h-screen md-surface-container">
    <!-- 导航抽屉 -->
    <Sidebar :is-open="sidebarOpen" @close="sidebarOpen = false" />

    <!-- 移动端遮罩 -->
    <transition name="backdrop-fade">
      <div
        v-if="sidebarOpen"
        @click="sidebarOpen = false"
        class="fixed inset-0 bg-black/40 z-30 sm:hidden"
      ></div>
    </transition>

    <div
      class="flex-1 flex flex-col transition-[margin] duration-200 min-w-0"
      :class="{ 'sm:ml-56': sidebarOpen }"
    >
      <!-- 顶栏 -->
      <header class="sticky top-0 z-20 md-surface border-b md-divider">
        <div class="mx-auto px-3 sm:px-5">
          <div class="flex items-center h-14 gap-2">
            <!-- 导航切换按钮 -->
            <button
              @click="sidebarOpen = !sidebarOpen"
              :aria-label="t('app.toggleNav')"
              class="md-icon-button focus:outline-none"
            >
              <svg xmlns="http://www.w3.org/2000/svg" class="h-[18px] w-[18px]" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65">
                <path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>

            <!-- 标题 -->
            <router-link to="/" class="flex items-center gap-2 group min-w-0">
              <h1 class="text-[15px] sm:text-base font-semibold tracking-tight text-md-on-surface group-hover:text-md-primary transition-colors truncate">
                {{ t('app.title') }}
              </h1>
            </router-link>

            <!-- 顶栏右侧：语言切换 + 日/夜间模式切换 -->
            <div class="ml-auto flex items-center gap-1">
              <LanguageSwitcher />
              <ThemeToggle />
            </div>
          </div>
        </div>
      </header>

      <!-- 页面内容 -->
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
import Sidebar from './components/Sidebar.vue';
import ThemeToggle from './components/ThemeToggle.vue';
import LanguageSwitcher from './components/LanguageSwitcher.vue';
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
