import { ref, computed, watchEffect } from 'vue'
import { zh } from './locales/zh.js'
import { ja } from './locales/ja.js'
import { en } from './locales/en.js'

const STORAGE_KEY = 'garupa-locale'
const SUPPORTED_LOCALES = ['zh', 'ja', 'en']

export const LOCALE_OPTIONS = [
  { value: 'zh', label: '简体中文', short: '简中' },
  { value: 'ja', label: '日本語', short: '日本語' },
  { value: 'en', label: 'English', short: 'EN' },
]

function getInitialLocale() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (SUPPORTED_LOCALES.includes(saved)) {
      return saved
    }
  } catch (_) {
    // ignore storage errors
  }

  if (typeof navigator !== 'undefined' && navigator.language) {
    const lang = navigator.language.toLowerCase()
    if (lang.startsWith('ja')) return 'ja'
    if (lang.startsWith('en')) return 'en'
  }
  return 'zh'
}

export const locale = ref(getInitialLocale())

export const dateLocaleTag = computed(() => {
  if (locale.value === 'ja') return 'ja-JP'
  if (locale.value === 'en') return 'en-US'
  return 'zh-CN'
})

const messages = { zh, ja, en }

export function t(key, params = {}) {
  const dict = messages[locale.value] || messages.zh
  let str = dict[key] ?? messages.zh[key] ?? key
  for (const [k, v] of Object.entries(params)) {
    str = str.replaceAll(`{${k}}`, String(v))
  }
  return str
}

export function formatCountdown(ms) {
  const pad = n => String(n).padStart(2, '0')
  const safeMs = Math.max(0, ms)
  const totalSec = Math.floor(safeMs / 1000)
  const d = Math.floor(totalSec / 86400)
  const h = Math.floor((totalSec % 86400) / 3600)
  const m = Math.floor((totalSec % 3600) / 60)
  const s = totalSec % 60

  if (locale.value === 'ja') {
    return `${pad(d)} 日 ${pad(h)} 時間 ${pad(m)} 分 ${pad(s)} 秒`
  }
  if (locale.value === 'en') {
    return `${pad(d)}d ${pad(h)}h ${pad(m)}m ${pad(s)}s`
  }
  return `${pad(d)} 日 ${pad(h)} 时 ${pad(m)} 分 ${pad(s)} 秒`
}

function syncDocumentMeta() {
  if (typeof document === 'undefined') return
  document.documentElement.lang = dateLocaleTag.value
}

export function setLocale(newLocale) {
  if (!SUPPORTED_LOCALES.includes(newLocale)) return
  locale.value = newLocale
  try {
    localStorage.setItem(STORAGE_KEY, newLocale)
  } catch (_) {
    // ignore storage errors
  }
  syncDocumentMeta()
}

watchEffect(() => {
  syncDocumentMeta()
})

export function useI18n() {
  return {
    locale,
    LOCALE_OPTIONS,
    setLocale,
    dateLocaleTag,
    t,
    formatCountdown,
  }
}
