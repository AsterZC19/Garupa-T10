<template>
  <div class="p-4 sm:p-6 max-w-7xl mx-auto">
    <!-- 顶部工具栏卡片：切换 + 月榜选择 + 刷新 -->
    <header class="md-elevated-card p-3 sm:px-4 sm:py-3 mb-4">
      <div class="flex flex-wrap items-center justify-between gap-2.5">
        <ModeToggle model-value="monthly" @update:model-value="goEvent" class="order-1" />
        <button @click="forceRefresh" :disabled="isRefreshing || isUpcoming" class="md-filled-button flex-shrink-0 min-w-[7.25rem] tabular-nums order-2 md:order-3">
          <span>{{ refreshButtonText }}</span>
        </button>
        <MdSelect
          :options="monthlyOptions"
          v-model="selectedMonthlyId"
          class="w-full md:max-w-md order-3 md:order-2 md:w-auto md:flex-1"
          :placeholder="t('monthly.selectPlaceholder')"
        />
      </div>
    </header>

    <!-- 月榜信息卡：标题 + 进度条 + KPI 概览 -->
    <section v-if="currentMonthly" class="mb-4 transition-opacity duration-150" :class="{ 'opacity-60': isRefreshing }">
      <div class="md-elevated-card p-4 sm:p-5">
        <div class="flex flex-col-reverse md:flex-row items-center md:items-stretch justify-between gap-5">
          <div class="flex-grow flex flex-col text-center min-w-0">
            <div class="flex flex-col justify-center flex-1">
              <h1 class="text-2xl font-bold mb-2 event-title bg-clip-text text-transparent bg-gradient-to-r from-sky-400 to-pink-400 hover:scale-105 transition-transform">
                {{ currentMonthly.name || t('monthly.titleFallback') }}
              </h1>
              <div class="flex flex-wrap items-center gap-x-3 gap-y-1.5 text-xs sm:text-[13px] text-md-on-surface-variant justify-center tabular-nums">
                <span class="md-chip md-chip--primary">{{ t('monthly.chip') }}</span>
                <span v-if="isUpcoming" class="md-chip md-chip--outlined">{{ t('common.upcomingChip') }}</span>
              </div>
            </div>
          </div>
          <div v-if="currentMonthly.banner_url" class="flex-shrink-0 flex items-center max-w-full">
            <img :src="currentMonthly.banner_url" alt="Monthly Ranking Banner" class="max-w-full h-auto rounded-lg border border-md-outline-variant" />
          </div>
        </div>

        <!-- 月榜进度条 -->
        <div v-if="monthlyProgress" class="mt-4 pt-3.5" style="border-top: 1px solid var(--md-sys-color-border-subtle);">
          <div class="flex items-center justify-between gap-2 text-xs mb-1.5 tabular-nums">
            <span class="font-medium text-md-on-surface">{{ monthlyProgress.percentLabel }}</span>
            <span class="text-md-on-surface-variant">{{ monthlyProgress.statusText }}</span>
          </div>
          <div class="h-1.5 w-full rounded-full overflow-hidden bg-md-surface-high">
            <div
              class="h-full rounded-full bg-md-primary transition-[width] duration-300"
              :style="{ width: `${monthlyProgress.percent}%` }"
            />
          </div>
          <div class="flex items-center justify-between gap-2 text-[11px] text-md-on-surface-variant mt-1.5 tabular-nums">
            <span>{{ t('common.start') }}{{ formatTs(currentMonthly.start_at) }}</span>
            <span>{{ t('common.end') }}{{ formatTs(currentMonthly.end_at) }}</span>
          </div>
        </div>

        <!-- 紧凑 KPI 概览条 -->
        <div
          v-if="!isUpcoming && kpiSummary"
          class="grid grid-cols-2 lg:grid-cols-4 gap-4 mt-4 pt-3.5"
          style="border-top: 1px solid var(--md-sys-color-border-subtle);"
        >
          <div class="min-w-0">
            <div class="text-[11px] text-md-on-surface-variant mb-0.5">{{ kpiLabels.first }}</div>
            <div class="text-base sm:text-lg font-semibold text-md-pt tabular-nums leading-tight truncate">
              {{ kpiSummary.firstPt }}
            </div>
            <div class="text-[11px] text-md-on-surface-variant tabular-nums mt-0.5 truncate">
              {{ kpiSummary.firstSub }}
            </div>
          </div>
          <div class="min-w-0">
            <div class="text-[11px] text-md-on-surface-variant mb-0.5">{{ kpiLabels.cutoff }}</div>
            <div class="text-base sm:text-lg font-semibold text-md-pt tabular-nums leading-tight truncate">
              {{ kpiSummary.cutoffPt }}
            </div>
            <div class="text-[11px] text-md-on-surface-variant tabular-nums mt-0.5 truncate">
              {{ kpiSummary.cutoffSub }}
            </div>
          </div>
          <div class="min-w-0">
            <div class="text-[11px] text-md-on-surface-variant mb-0.5">{{ kpiLabels.fastest }}</div>
            <div class="text-base sm:text-lg font-semibold text-md-increment tabular-nums leading-tight truncate">
              {{ kpiSummary.fastestSpeed }}
            </div>
            <div class="text-[11px] text-md-on-surface-variant tabular-nums mt-0.5 truncate" :title="kpiSummary.fastestSub">
              {{ kpiSummary.fastestSub }}
            </div>
          </div>
          <div class="min-w-0">
            <div class="text-[11px] text-md-on-surface-variant mb-0.5">{{ kpiLabels.active }}</div>
            <div class="text-base sm:text-lg font-semibold text-md-pt tabular-nums leading-tight truncate">
              {{ kpiSummary.activeRatio }}
            </div>
            <div class="text-[11px] text-md-on-surface-variant tabular-nums mt-0.5 truncate">
              {{ kpiSummary.updatedShort }}
            </div>
          </div>
        </div>
      </div>
    </section>

    <main class="space-y-4">
      <!-- T10 时速 + 热力图卡片 -->
      <div v-if="!isUpcoming" class="md-elevated-card overflow-hidden transition-opacity duration-150" :class="{ 'opacity-60': isRefreshing }">
        <div
          class="flex flex-wrap items-center justify-between gap-2 px-4 py-3"
          style="border-bottom: 1px solid var(--md-sys-color-border-subtle);"
        >
          <h3 class="md-section-title">
            {{ t('monthly.t10SpeedTitle') }}
          </h3>
          <span class="text-[11px] tabular-nums text-md-on-surface-variant whitespace-nowrap">
            {{ t('table.updatedAt', { time: tableUpdatedTime }) }}
          </span>
        </div>
        <TopPlayersTable :players="topPlayers" :heatmap-data="heatmapData" embedded />
      </div>

      <!-- 月榜曲线卡片 -->
      <div v-if="!isUpcoming" class="md-elevated-card overflow-hidden">
        <div
          class="flex items-center justify-between px-4 py-3"
          style="border-bottom: 1px solid var(--md-sys-color-border-subtle);"
        >
          <h3 class="md-section-title">
            {{ t('monthly.ptCurveTitle') }}
          </h3>
        </div>
        <div class="p-3 sm:p-4">
          <div v-if="isChartLoading" class="h-[680px] sm:h-[780px] md:h-[860px] flex items-center justify-center text-sm text-md-on-surface-variant">
            <span class="animate-pulse">{{ t('common.chartLoading') }}</span>
          </div>
          <ChartComponent v-else :series="chartSeries" :current-event="chartEvent" />
        </div>
      </div>

      <!-- 未开始占位 -->
      <div v-if="isUpcoming" class="md-elevated-card px-6 py-12 text-center">
        <div class="text-lg font-semibold mb-1.5">{{ t('monthly.upcomingTitle') }}</div>
        <div class="text-sm text-md-on-surface-variant mb-5">{{ t('monthly.upcomingSubtitle') }}</div>
        <div class="text-4xl sm:text-5xl font-semibold tabular-nums tracking-tight text-md-primary">{{ countdownText }}</div>
      </div>

      <!-- 页脚 -->
      <footer class="pt-3 pb-1 text-center text-xs text-md-on-surface-variant">
        {{ t('common.builtByPrefix') }}<span>Garupa T10</span>{{ t('common.builtBySuffix') }}
        <a href="https://github.com/AsterZC19/Garupa-T10" target="_blank" rel="noopener" class="underline underline-offset-2 hover:text-md-primary transition-colors">
          GitHub
        </a>
      </footer>
    </main>
  </div>
</template>

<script setup>
import api from '../api'
import ModeToggle from '../components/ModeToggle.vue'
import MdSelect from '../components/MdSelect.vue'
import TopPlayersTable from '../components/TopPlayersTable.vue'
import ChartComponent from '../components/ChartComponent.vue'
import { shallowRef, ref, onMounted, onUnmounted, watch, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { formatTs } from '../utils.js'
import { useI18n } from '../i18n.js'

const { t, formatCountdown, locale } = useI18n()
const route = useRoute()
const router = useRouter()

const monthlyList = ref([])
const selectedMonthlyId = ref(null)
const currentMonthly = ref(null)
const nowTs = ref(Date.now())
const topPlayers = ref([])
const chartSeries = shallowRef({})
const heatmapData = ref({ ref_ts: null, global_max: 0, players: {} })
const lastTopPlayersContext = ref(null)
const isInitialLoad = ref(true)

const monthlyOptions = computed(() =>
  (monthlyList.value || []).map(m => ({
    value: String(m.monthly_id),  // 与 selectedMonthlyId（字符串）严格匹配，和活动选择器一致
    label: `${m.monthly_id} - ${m.name || ''} (${formatTs(m.start_at)})`,
  }))
)

const isUpcoming = computed(() => {
  if (!currentMonthly.value) return false
  return nowTs.value < currentMonthly.value.start_at
})

// ChartComponent 需要 currentEvent 来设置时间轴范围/缩放边界
const chartEvent = computed(() => {
  if (!currentMonthly.value) return null
  return {
    event_id: `monthly_${currentMonthly.value.monthly_id}`,
    start_at: currentMonthly.value.start_at,
    end_at: currentMonthly.value.end_at,
  }
})

const countdownText = computed(() => {
  if (!isUpcoming.value || !currentMonthly.value) return ''
  return formatCountdown(currentMonthly.value.start_at - nowTs.value)
})

function formatCompactDuration(ms) {
  const safe = Math.max(0, ms)
  const totalMin = Math.floor(safe / 60000)
  const d = Math.floor(totalMin / 1440)
  const h = Math.floor((totalMin % 1440) / 60)
  const m = totalMin % 60
  if (locale.value === 'en') {
    if (d > 0) return `${d}d ${h}h`
    if (h > 0) return `${h}h ${m}m`
    return `${m}m`
  }
  if (locale.value === 'ja') {
    if (d > 0) return `${d}日 ${h}時間`
    if (h > 0) return `${h}時間 ${m}分`
    return `${m}分`
  }
  if (d > 0) return `${d} 天 ${h} 小时`
  if (h > 0) return `${h} 小时 ${m} 分`
  return `${m} 分钟`
}

const monthlyProgress = computed(() => {
  const m = currentMonthly.value
  if (!m || typeof m.start_at !== 'number' || typeof m.end_at !== 'number' || m.end_at <= m.start_at) {
    return null
  }
  const total = m.end_at - m.start_at
  const now = nowTs.value
  if (now < m.start_at) {
    return {
      percent: 0,
      percentLabel: '0%',
      statusText: locale.value === 'en' ? 'Not started' : locale.value === 'ja' ? '開催前' : '未开始',
    }
  }
  if (now >= m.end_at) {
    return {
      percent: 100,
      percentLabel: '100%',
      statusText: locale.value === 'en' ? 'Ended' : locale.value === 'ja' ? '終了' : '已结束',
    }
  }
  const elapsed = now - m.start_at
  const remaining = m.end_at - now
  const pct = Math.max(0, Math.min(100, (elapsed / total) * 100))
  const eStr = formatCompactDuration(elapsed)
  const rStr = formatCompactDuration(remaining)
  const statusText = locale.value === 'en'
    ? `Elapsed ${eStr} · ${rStr} left`
    : locale.value === 'ja'
      ? `経過 ${eStr} · 残り ${rStr}`
      : `已进行 ${eStr} · 剩余 ${rStr}`
  return {
    percent: pct,
    percentLabel: `${pct.toFixed(1)}%`,
    statusText,
  }
})

const kpiLabels = computed(() => {
  if (locale.value === 'en') {
    return { first: 'T1 Score', cutoff: 'T10 Score', fastest: 'Peak Speed', active: 'Active' }
  }
  if (locale.value === 'ja') {
    return { first: 'T1 スコア', cutoff: 'T10 スコア', fastest: '最高時速', active: 'アクティブ' }
  }
  return { first: 'T1 分数', cutoff: 'T10 分数', fastest: '最高时速', active: '当前活跃' }
})

const tableUpdatedTime = computed(() => {
  const timestamps = (topPlayers.value || [])
    .map(p => p.score_updated_at)
    .filter(ts => typeof ts === 'number')
  if (!timestamps.length) return '-'
  return formatTs(Math.max(...timestamps))
})

const kpiSummary = computed(() => {
  const list = topPlayers.value || []
  if (!list.length) return null
  const first = list[0]
  const second = list[1]
  const last = list[list.length - 1]
  const firstPtNum = typeof first?.pt === 'number' ? first.pt : null
  const secondPtNum = typeof second?.pt === 'number' ? second.pt : null
  const lastPtNum = typeof last?.pt === 'number' ? last.pt : null

  const firstPt = firstPtNum !== null ? `${firstPtNum.toLocaleString()} PT` : '—'
  const firstSub = firstPtNum !== null && secondPtNum !== null
    ? (locale.value === 'en'
        ? `Lead T2 +${(firstPtNum - secondPtNum).toLocaleString()}`
        : locale.value === 'ja'
          ? `T2 差 +${(firstPtNum - secondPtNum).toLocaleString()}`
          : `领先 T2 +${(firstPtNum - secondPtNum).toLocaleString()}`)
    : '—'

  const cutoffPt = lastPtNum !== null ? `${lastPtNum.toLocaleString()} PT` : '—'
  const cutoffSub = typeof last?.hourly_speed === 'number' && last.hourly_speed > 0
    ? (locale.value === 'en'
        ? `Speed +${last.hourly_speed.toLocaleString()} PT/h`
        : `${locale.value === 'ja' ? '時速' : '时速'} +${last.hourly_speed.toLocaleString()} PT/h`)
    : (firstPtNum !== null && lastPtNum !== null
        ? (locale.value === 'en'
            ? `Gap T1 -${(firstPtNum - lastPtNum).toLocaleString()}`
            : locale.value === 'ja'
              ? `T1 差 -${(firstPtNum - lastPtNum).toLocaleString()}`
              : `距 T1 -${(firstPtNum - lastPtNum).toLocaleString()}`)
        : '—')

  let fastestPlayer = null
  let activeCount = 0
  for (const p of list) {
    if (typeof p?.hourly_speed === 'number' && p.hourly_speed > 0) {
      activeCount++
      if (!fastestPlayer || p.hourly_speed > fastestPlayer.hourly_speed) {
        fastestPlayer = p
      }
    }
  }
  const fastestSpeed = fastestPlayer ? `+${fastestPlayer.hourly_speed.toLocaleString()} PT/h` : '—'
  const fastestSub = fastestPlayer ? `T${fastestPlayer.rank || '-'} ${fastestPlayer.name || ''}`.trim() : '—'

  const activeRatio = `${activeCount} / ${list.length}`
  const timestamps = list.map(p => p.score_updated_at).filter(ts => typeof ts === 'number')
  const timeStr = timestamps.length ? formatTs(Math.max(...timestamps), 'time') : '—'
  const updatedShort = locale.value === 'en'
    ? `Updated ${timeStr}`
    : locale.value === 'ja'
      ? `更新 ${timeStr}`
      : `更新于 ${timeStr}`

  return { firstPt, firstSub, cutoffPt, cutoffSub, fastestSpeed, fastestSub, activeRatio, updatedShort }
})

const isRefreshing = ref(false)
const isChartLoading = ref(false)
const refreshInterval = ref(null)
const REFRESH_INTERVAL_SECONDS = 2 * 60
const countdown = ref(REFRESH_INTERVAL_SECONDS)

const refreshButtonText = computed(() => {
  if (isRefreshing.value) return t('common.refreshing')
  if (isChartLoading.value) return t('common.chartLoading')
  return t('common.refreshCountdown', { sec: countdown.value })
})

function goEvent() {
  router.push({ name: 'Home' })
}

async function loadChartDataAsync(mid, interval) {
  if (!mid) return
  isChartLoading.value = true
  try {
    const res = await api.get(`/api/monthly/${mid}/chart?interval=${interval}`)
    chartSeries.value = res.data
  } catch (error) {
    console.error('获取月榜图表数据失败:', error)
    chartSeries.value = {}
  } finally {
    isChartLoading.value = false
  }
}

async function loadHeatmapData(mid, uids = []) {
  if (!mid) return
  try {
    const params = new URLSearchParams()
    if (uids && uids.length) params.append('uids', uids.join(','))
    const res = await api.get(`/api/monthly/${mid}/heatmap?${params.toString()}`)
    heatmapData.value = res.data
  } catch (error) {
    console.error('获取月榜热力图数据失败:', error)
    heatmapData.value = { ref_ts: null, global_max: 0, players: {} }
  }
}

async function loadMonthlyData(mid, force = false, loadChart = true) {
  if (!mid) return
  isRefreshing.value = true
  try {
    const eventParams = new URLSearchParams()
    if (force) eventParams.append('force', 'true')

    let detailRes
    try {
      detailRes = await api.get(`/api/monthly/${mid}`)
    } catch (error) {
      if (error?.response?.status === 404) {
        router.replace({ name: 'NotFound' })
        return
      }
      throw error
    }
    currentMonthly.value = detailRes.data

    if (isUpcoming.value) {
      topPlayers.value = []
      heatmapData.value = { ref_ts: null, global_max: 0, players: {} }
      chartSeries.value = {}
      return
    }

    const topPlayersParams = new URLSearchParams()
    topPlayersParams.set('limit', 10)
    topPlayersParams.set('refresh', 'true')
    if (force) topPlayersParams.set('force', 'true')

    const topPlayersRes = await api.get(`/api/monthly/${mid}/top_players?${topPlayersParams.toString()}`)

    const displayedUids = (topPlayersRes.data || []).map(p => p.uid)
    if (displayedUids.length > 0) {
      await loadHeatmapData(mid, displayedUids)
    } else {
      heatmapData.value = { ref_ts: null, global_max: 0, players: {} }
    }

    const contextKey = `monthly-${mid}`
    const previousPlayers = lastTopPlayersContext.value === contextKey
      ? new Map(topPlayers.value.map(p => [p.uid, p]))
      : new Map()

    topPlayers.value = topPlayersRes.data.map(player => {
      const prev = previousPlayers.get(player.uid)
      const ptIncrease = prev && typeof player.pt === 'number' && typeof prev.pt === 'number'
        ? player.pt - prev.pt
        : null
      return { ...player, ptIncrease }
    })
    lastTopPlayersContext.value = contextKey
  } catch (error) {
    console.error('获取月榜数据失败:', error)
    topPlayers.value = []
  } finally {
    isRefreshing.value = false
    countdown.value = REFRESH_INTERVAL_SECONDS
  }

  if (loadChart && !isUpcoming.value) {
    loadChartDataAsync(mid, '15m')
  }
}

async function forceRefresh() {
  if (selectedMonthlyId.value && !isRefreshing.value) {
    await loadMonthlyData(selectedMonthlyId.value, true)
  }
}

async function loadMonthlyList() {
  try {
    const res = await api.get('/api/monthly/')
    const list = res.data.sort((a, b) => b.monthly_id - a.monthly_id)
    monthlyList.value = list
    return list
  } catch (error) {
    console.error('获取月榜列表失败:', error)
    return []
  }
}

watch(selectedMonthlyId, (newId) => {
  // 用路径导航（/monthly/{id}），确保路由参数更新触发加载
  if (newId && String(newId) !== String(route.params.monthlyId)) {
    router.push(`/monthly/${String(newId)}`)
  }
})

watch(() => route.params.monthlyId, (newId) => {
  const newMid = newId ? String(newId) : null
  selectedMonthlyId.value = newMid
  if (newMid) {
    const force = isInitialLoad.value
    isInitialLoad.value = false
    loadMonthlyData(newMid, force)
  }
}, { immediate: true })

function isPeriodEnded() {
  if (!currentMonthly.value) return true
  return Date.now() > currentMonthly.value.end_at + 3600000
}

onMounted(async () => {
  const list = await loadMonthlyList()
  if (!route.params.monthlyId) {
    try {
      const cur = await api.get('/api/monthly/current')
      if (cur.status === 200 && cur.data.monthly_id) {
        router.replace(`/monthly/${cur.data.monthly_id}`)
      } else if (list.length > 0) {
        router.replace(`/monthly/${list[0].monthly_id}`)
      }
    } catch (error) {
      if (list.length > 0) {
        router.replace(`/monthly/${list[0].monthly_id}`)
      }
    }
  }

  countdown.value = REFRESH_INTERVAL_SECONDS
  refreshInterval.value = setInterval(() => {
    nowTs.value = Date.now()
    if (isRefreshing.value) return
    if (document.hidden) return
    if (countdown.value > 0) {
      countdown.value--
    } else {
      if (!isPeriodEnded() && !isUpcoming.value) {
        loadMonthlyData(selectedMonthlyId.value, false, false)
      }
      countdown.value = REFRESH_INTERVAL_SECONDS
    }
  }, 1000)

  if (!isPeriodEnded()) {
    countdown.value = 10
  }
})

onUnmounted(() => {
  if (refreshInterval.value) clearInterval(refreshInterval.value)
})
</script>

<style>
.event-title {
  text-shadow: 0 0 1px rgba(0, 0, 0, 0.1);
  animation: titleFade 0.5s ease-in-out;
}

@keyframes titleFade {
  from {
    opacity: 0;
    transform: translateY(-10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
</style>
