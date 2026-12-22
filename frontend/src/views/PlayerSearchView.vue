<template>
  <!-- 页面容器：最小高度撑满屏幕，flex 布局 -->
  <div class="min-h-screen flex flex-col md-surface-container">

    <!-- 主体内容 -->
    <main class="flex-1 p-4 sm:p-5 lg:p-6 max-w-7xl mx-auto w-full">

      <!-- 搜索框 -->
      <div class="max-w-xl mx-auto mb-5 md-elevated-card p-4 sm:p-5 space-y-3">
        <div class="flex items-center gap-2">
          <svg
            aria-hidden="true"
            class="h-4 w-4 text-md-primary shrink-0"
            fill="none"
            viewBox="0 0 24 24"
            stroke="currentColor"
            stroke-width="1.65"
          >
            <path stroke-linecap="round" stroke-linejoin="round" d="M15.75 6a3.75 3.75 0 1 1-7.5 0 3.75 3.75 0 0 1 7.5 0ZM4.5 20.118a7.5 7.5 0 0 1 15 0A17.933 17.933 0 0 1 12 21.75c-2.676 0-5.216-.584-7.5-1.632Z" />
          </svg>
          <h1 class="text-[15px] font-semibold tracking-tight text-md-on-surface">{{ t('player.title') }}</h1>
        </div>
        <PlayerSearch v-model="inputUid" @search="handleSearch" />
      </div>

      <!-- 加载状态 -->
      <div v-if="isLoading" class="text-center py-12">
        <p class="text-sm text-md-on-surface-variant">{{ t('common.loading') }}</p>
      </div>

      <!-- 查到玩家（实时资料 或 本地归档战绩） -->
      <div
        v-else-if="(playerData && playerData.profile) || hasLocalCareer"
        class="space-y-4 sm:space-y-5"
      >
        <div
          v-if="playerData && playerData.profile"
          class="md-elevated-card overflow-hidden w-full"
        >
          <div class="lg:flex">

            <!-- 左列：头像、基础信息、称号、自我介绍 -->
            <div class="lg:w-[46%] xl:w-[44%] p-5 sm:p-6 space-y-5">

              <!-- 头像 -->
              <div v-if="leaderCardIllustUrl" class="relative rounded-lg overflow-hidden">
                <img
                  :src="leaderCardIllustUrl"
                  alt="Player Illustration"
                  class="w-full h-auto object-cover block"
                />
              </div>

              <!-- 基本资料 -->
              <div class="text-center space-y-1.5">
                <div ref="usernameAnchor" class="flex items-center justify-center gap-1.5">
                  <h2 class="min-w-0 break-all text-2xl sm:text-3xl font-semibold tracking-tight text-md-on-surface">
                    {{ playerData.name || playerData.profile.userName || '&nbsp;' }}
                  </h2>
                  <PlayerNameHistory :key="playerData.uid" :uid="playerData.uid" :entries="playerData.name_history" :anchor="usernameAnchor" />
                </div>
                <div class="flex flex-wrap items-center justify-center gap-2 text-xs text-md-on-surface-variant tabular-nums">
                  <span class="font-mono">
                    UID {{ playerData.profile.publishUserIdFlg ? playerData.profile.userId : t('player.privateId') }}
                  </span>
                  <span class="text-md-outline" aria-hidden="true">·</span>
                  <span>
                    {{ t('player.rank', { rank: playerData.profile.rank }) }}
                  </span>
                </div>
              </div>

              <!-- 称号 -->
              <div
                v-if="playerData.profile.userProfileDegreeMap && playerData.profile.userProfileDegreeMap.entries && allDegreesData"
                class="w-full overflow-visible"
              >
                <div class="flex flex-wrap justify-center items-center gap-2 w-full">
                  <DegreeDisplay
                    v-for="degree in playerData.profile.userProfileDegreeMap.entries"
                    :key="degree.degreeId"
                    :degreeId="degree.degreeId"
                    :allDegreesData="allDegreesData"
                    :displayWidth="150"
                  />
                </div>
              </div>

              <!-- 签名 -->
              <div
                v-if="playerData.profile.introduction"
                class="max-w-md mx-auto pt-4 border-t border-[var(--md-sys-color-border-subtle)] text-center"
              >
                <p class="text-[13px] leading-relaxed text-md-on-surface-variant break-words">
                  {{ playerData.profile.introduction }}
                </p>
              </div>
            </div>

            <!-- 右列：T10 记录、主乐队、综合力、乐队等级、角色等级、基建等级 -->
            <div class="lg:w-[54%] xl:w-[56%] p-5 sm:p-6 space-y-6 border-t lg:border-t-0 lg:border-l border-[var(--md-sys-color-border-subtle)]">

            <!-- T10 记录（肝榜 + 歌榜） -->
            <div class="border-b border-[var(--md-sys-color-border-subtle)] pb-6">
              <PlayerT10Grid
                :records="mergedEventRecords"
                :song-records="songRankingRecords"
                :all-degrees-data="allDegreesData"
              />
            </div>

            <!-- 主乐队 -->
            <div v-if="sortedCards" class="w-full space-y-3">
              <h3 class="md-section-title">{{ t('player.mainBand') }}</h3>
              <div class="flex flex-nowrap justify-center items-start gap-1 sm:gap-2 overflow-x-auto pb-1">
                <div
                  v-for="card in sortedCards"
                  :key="card.situationId"
                  class="flex-shrink-0 flex flex-col items-center"
                >
                  <CardIcon
                    :cardId="card.situationId"
                    :isTrained="card.trainingStatus"
                    :rarity="card.rarity"
                    :attribute="card.attribute"
                    :bandId="card.bandId"
                    :resourceSetName="card.resourceSetName"
                    :ripId="card.rip_id"
                    :skillLevel="card.skillLevel"
                    :limitBreakRank="card.limitBreakRank"
                    :size="62"
                  />
                  <span class="mt-1 text-[11px] font-medium text-md-on-surface-variant tabular-nums leading-none">
                    +{{ card.cardBonus?.toLocaleString() || 0 }}
                  </span>
                </div>
              </div>
            </div>

            <!-- 综合力 -->
            <div v-if="playerData.bp" class="w-full space-y-3 pb-6 border-b border-[var(--md-sys-color-border-subtle)]">
              <div class="flex items-baseline justify-between gap-2">
                <h3 class="md-section-title">{{ t('player.bandPower') }}</h3>
                <div class="tabular-nums">
                  <span class="text-[11px] font-medium text-md-on-surface-variant uppercase tracking-wider mr-1.5">TOTAL</span>
                  <span class="text-lg font-semibold text-md-pt">{{ playerData.bp.total.toLocaleString() }}</span>
                </div>
              </div>

              <div class="pt-1 grid grid-cols-3 gap-4 sm:gap-6">
                <!-- Performance -->
                <div>
                  <div class="flex justify-between items-baseline text-[11px] mb-1.5">
                    <span class="font-semibold text-rose-600 dark:text-rose-400">PERF</span>
                    <span class="font-medium text-md-on-surface tabular-nums">
                      {{ Math.round(playerData.bp.performance).toLocaleString() }}
                    </span>
                  </div>
                  <div class="h-1 bg-md-surface-highest rounded-full overflow-hidden">
                    <div
                      class="h-full bg-rose-500 dark:bg-rose-400 rounded-full transition-all duration-300"
                      :style="{ width: Math.min(100, playerData.bp.performance / (playerData.bp.total * 0.45) * 100) + '%' }"
                    ></div>
                  </div>
                </div>

                <!-- Technique -->
                <div>
                  <div class="flex justify-between items-baseline text-[11px] mb-1.5">
                    <span class="font-semibold text-sky-600 dark:text-sky-400">TECH</span>
                    <span class="font-medium text-md-on-surface tabular-nums">
                      {{ Math.round(playerData.bp.technique).toLocaleString() }}
                    </span>
                  </div>
                  <div class="h-1 bg-md-surface-highest rounded-full overflow-hidden">
                    <div
                      class="h-full bg-sky-500 dark:bg-sky-400 rounded-full transition-all duration-300"
                      :style="{ width: Math.min(100, playerData.bp.technique / (playerData.bp.total * 0.45) * 100) + '%' }"
                    ></div>
                  </div>
                </div>

                <!-- Visual -->
                <div>
                  <div class="flex justify-between items-baseline text-[11px] mb-1.5">
                    <span class="font-semibold text-amber-600 dark:text-amber-400">VIS</span>
                    <span class="font-medium text-md-on-surface tabular-nums">
                      {{ Math.round(playerData.bp.visual).toLocaleString() }}
                    </span>
                  </div>
                  <div class="h-1 bg-md-surface-highest rounded-full overflow-hidden">
                    <div
                      class="h-full bg-amber-500 dark:bg-amber-400 rounded-full transition-all duration-300"
                      :style="{ width: Math.min(100, playerData.bp.visual / (playerData.bp.total * 0.45) * 100) + '%' }"
                    ></div>
                  </div>
                </div>
              </div>
            </div>

            <!-- 乐队等级 -->
            <div v-if="playerData.profile.bandRankMap && playerData.profile.bandRankMap.entries" class="pb-6 border-b border-[var(--md-sys-color-border-subtle)] space-y-3">
              <h3 class="md-section-title">{{ t('player.bandRank') }}</h3>
              <div class="flex flex-wrap justify-start gap-x-5 gap-y-3">
                <div
                  v-for="(rank, bandId) in playerData.profile.bandRankMap.entries"
                  :key="bandId"
                  class="flex flex-col items-center min-w-[36px]"
                >
                  <img
                    :src="`https://bestdori.com/res/icon/band_${bandId}.svg`"
                    :alt="`Band ${bandId}`"
                    class="h-7 w-7 mb-1"
                  />
                  <span class="text-xs font-semibold text-md-on-surface tabular-nums leading-none">{{ rank }}</span>
                </div>
              </div>
            </div>

            <!-- 角色等级 -->
            <div
              v-if="playerData.profile.userCharacterRankMap && playerData.profile.userCharacterRankMap.entries"
              class="space-y-3"
              :class="{ 'pb-6 border-b border-[var(--md-sys-color-border-subtle)]': playerData.area_items && playerData.area_items.length }"
            >
              <h3 class="md-section-title">{{ t('player.charRank') }}</h3>
              <div class="grid grid-cols-5 sm:grid-cols-7 md:grid-cols-10 gap-2.5 text-center">
                <div
                  v-for="(char, charId) in playerData.profile.userCharacterRankMap.entries"
                  :key="charId"
                  class="flex flex-col items-center"
                >
                  <div class="h-7 w-7 rounded-full overflow-hidden border border-[var(--md-sys-color-border-subtle)] mb-1 flex-shrink-0">
                    <img
                      :src="`https://bestdori.com/res/icon/chara_icon_${charId}.png`"
                      :alt="`Character ${charId}`"
                      class="w-full h-full object-cover"
                    />
                  </div>
                  <span class="text-[10px] font-medium text-md-on-surface-variant tabular-nums leading-none">{{ char.rank }}</span>
                </div>
              </div>
            </div>

            <!-- 基建等级 -->
            <div v-if="playerData.area_items && playerData.area_items.length" class="space-y-2.5">
              <h3 class="md-section-title">{{ t('player.areaItems') }}</h3>
              <div class="grid grid-cols-1 sm:grid-cols-2 gap-x-8">
                <div
                  v-for="item in playerData.area_items"
                  :key="item.id"
                  class="flex items-center justify-between gap-3 py-2 border-b border-[var(--md-sys-color-border-subtle)]"
                >
                  <span class="text-[13px] text-md-on-surface truncate">{{ item.names?.[locale] || item.name }}</span>
                  <span class="text-xs font-semibold text-md-pt tabular-nums flex-shrink-0">Lv.{{ item.level }}</span>
                </div>
              </div>
            </div>

            </div>
          </div>
        </div>

        <!-- 仅本地有归档记录但实时名片不可用时的提示头 -->
        <div v-else class="md-elevated-card p-4 sm:p-6 space-y-4">
          <div class="text-center space-y-1">
            <div class="text-lg font-semibold font-mono tabular-nums text-md-on-surface">UID: {{ searchedUid }}</div>
            <p class="text-xs text-md-on-surface-variant">{{ t('player.localOnlyNotice') }}</p>
          </div>
          <div v-if="mergedEventRecords.length > 0 || songRankingRecords.length > 0" class="pt-4 border-t border-[var(--md-sys-color-border-subtle)]">
            <PlayerT10Grid
              :records="mergedEventRecords"
              :song-records="songRankingRecords"
              :all-degrees-data="allDegreesData"
              grid-class="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-2"
            />
          </div>
        </div>

        <!-- 历届活动与月榜 PT 曲线 + 多期对比 -->
        <PlayerCareerSection
          :uid="searchedUid"
          :current-name="currentPlayerName"
          :merged-events="mergedEventRecords"
          :monthly-records="careerData.monthly"
          :all-degrees-data="allDegreesData"
        />
      </div>

      <!-- 未找到玩家 -->
      <div v-else-if="searchedUid && !isLoading" class="max-w-md mx-auto md-panel p-6 text-center space-y-1">
        <p class="text-base font-semibold text-md-error">{{ t('player.notFound') }}</p>
        <p class="text-xs font-mono tabular-nums text-md-on-surface-variant">UID: {{ searchedUid }}</p>
      </div>

      <!-- 初始提示 -->
      <div v-else class="max-w-md mx-auto text-center py-8">
        <p class="text-sm text-md-on-surface-variant">{{ t('player.emptyPrompt') }}</p>
      </div>
    </main>

    <!-- 页脚 -->
    <footer class="mt-8 text-center text-xs text-md-on-surface-variant py-4 border-t border-md-outline-variant">
      {{ t('common.builtByPrefix') }}<span>Garupa T10</span>{{ t('common.builtBySuffix') }}
      <a
        href="https://github.com/AsterZC19/Garupa-T10"
        target="_blank"
        rel="noopener"
        class="underline underline-offset-2 transition-colors hover:text-md-primary"
      >GitHub</a>
    </footer>
  </div>
</template>

<script setup>
import { ref, watch, computed, onMounted } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import api from '../api';
import PlayerSearch from '../components/PlayerSearch.vue';
import PlayerNameHistory from '../components/PlayerNameHistory.vue';
import PlayerT10Grid from '../components/PlayerT10Grid.vue';
import PlayerCareerSection from '../components/PlayerCareerSection.vue';
import DegreeDisplay from '../components/DegreeDisplay.vue';
import CardIcon from '../components/CardIcon.vue';
import { useI18n } from '../i18n.js';

const { t, locale } = useI18n();

const allDegreesData = ref(null);
const usernameAnchor = ref(null);

const DEGREES_CACHE_KEY = 't10_degrees_cache'
const DEGREES_CACHE_TTL = 24 * 3600 * 1000 // 24 hours

function loadDegreesFromCache() {
  try {
    const cached = sessionStorage.getItem(DEGREES_CACHE_KEY)
    if (cached) {
      const { data, ts } = JSON.parse(cached)
      if (Date.now() - ts < DEGREES_CACHE_TTL) {
        return data
      }
    }
  } catch (e) { /* ignore parse errors */ }
  return null
}

function saveDegreesToCache(data) {
  try {
    sessionStorage.setItem(DEGREES_CACHE_KEY, JSON.stringify({ data, ts: Date.now() }))
  } catch (e) { /* ignore storage full */ }
}

onMounted(async () => {
  const cached = loadDegreesFromCache()
  if (cached) {
    allDegreesData.value = cached
    return
  }
  try {
    const response = await fetch('/api/degrees/all.3.json');
    const data = await response.json()
    allDegreesData.value = data
    saveDegreesToCache(data)
  } catch (error) {
    console.error('Failed to fetch degrees data:', error);
  }
});

const route = useRoute();
const router = useRouter();

const inputUid = ref('');
const searchedUid = ref('');
const playerData = ref(null);
const isLoading = ref(false);
const earnedDegrees = ref([]);
const careerData = ref({ events: [], monthly: [], song_ranking_records: [] });
const leaderCardIllustUrl = ref(null);
let activeRequestId = 0;

const songRankingRecords = computed(() => careerData.value?.song_ranking_records || []);

const hasLocalCareer = computed(() =>
  (careerData.value?.events?.length || 0) > 0
  || (careerData.value?.monthly?.length || 0) > 0
  || songRankingRecords.value.length > 0
);

const currentPlayerName = computed(() =>
  playerData.value?.name || playerData.value?.profile?.userName || ''
);

const isValidT10Rank = (rank) => {
  const n = Number(rank);
  return Number.isInteger(n) && n >= 1 && n <= 10;
};

const mergedEventRecords = computed(() => {
  const byId = new Map();

  for (const ev of careerData.value?.events || []) {
    if (!isValidT10Rank(ev?.rank)) continue;
    const eid = String(ev.event_id);
    byId.set(eid, { ...ev, event_id: eid });
  }

  for (const deg of earnedDegrees.value || []) {
    if (!isValidT10Rank(deg?.rank)) continue;
    const eid = String(deg.event_id);
    if (!byId.has(eid)) {
      byId.set(eid, {
        event_id: eid,
        rank: deg.rank,
        pt: null,
        name_used: null,
        signature: '',
        event_name: null,
        event_type: null,
        start_at: null,
        end_at: null,
        has_local_detail: false,
        has_chart: false,
      });
    }
  }

  for (const t10 of playerData.value?.t10_events || []) {
    if (!isValidT10Rank(t10?.rank)) continue;
    const eid = String(t10.event_id);
    if (!byId.has(eid)) {
      byId.set(eid, {
        event_id: eid,
        rank: t10.rank,
        pt: null,
        name_used: null,
        signature: '',
        event_name: null,
        event_type: null,
        start_at: null,
        end_at: null,
        has_local_detail: false,
        has_chart: false,
      });
    }
  }

  return Array.from(byId.values()).sort((a, b) => (Number(b.event_id) || 0) - (Number(a.event_id) || 0));
});

watch(playerData, async (newPlayerData) => {
  if (!newPlayerData || !newPlayerData.profile) {
    leaderCardIllustUrl.value = null;
    return;
  }

  const profile = newPlayerData.profile;
  let cardId = null;
  let isTrained = false;

  if (profile.userProfileSituation) {
    cardId = profile.userProfileSituation.situationId;
    isTrained = profile.userProfileSituation.illust === 'after_training';
  } else if (profile.userIllust) {
    cardId = profile.userIllust.cardId;
    isTrained = !!profile.userIllust.trainingStatus;
  } else {
    const leaderId = profile.mainUserDeck?.leader;
    if (leaderId) {
      const leaderCard = profile.mainDeckUserSituations?.entries.find(s => s.situationId === leaderId);
      if (leaderCard) {
        cardId = leaderCard.situationId;
        isTrained = leaderCard.trainingStatus === 'done';
      }
    }
  }

  if (cardId) {
    const trainingString = isTrained ? '_after_training' : '_normal';
    let cardDetails = newPlayerData.enriched_cards?.find(card => card.situationId === cardId);

    if (!cardDetails?.resourceSetName) {
      try {
        const res = await api.get(`/api/cards/${cardId}`);
        cardDetails = res.data;
      } catch (error) {
        cardDetails = null;
      }
    }

    if (cardDetails?.resourceSetName) {
      leaderCardIllustUrl.value = `https://bestdori.com/assets/jp/characters/resourceset/${cardDetails.resourceSetName}_rip/trim${trainingString}.png`;
    } else {
      leaderCardIllustUrl.value = `https://bestdori.com/res/card/${cardId}_rip/trim${trainingString}.png`;
    }
  } else {
    leaderCardIllustUrl.value = null;
  }
}, { immediate: true });

const handleSearch = () => {
  if (inputUid.value) {
    router.push({ path: `/player/${inputUid.value}` });
  }
};

const fetchPlayerData = async (playerUid) => {
  if (!playerUid) return;
  const reqId = ++activeRequestId;
  isLoading.value = true;
  playerData.value = null;
  earnedDegrees.value = [];
  careerData.value = { events: [], monthly: [], song_ranking_records: [] };
  searchedUid.value = playerUid;
  try {
    const [playerRes, degreesRes, careerRes] = await Promise.allSettled([
      api.get(`/api/player/${playerUid}`),
      api.get(`/api/degrees/player/${playerUid}/all_degrees`),
      api.get(`/api/player/${playerUid}/career`),
    ]);
    if (reqId !== activeRequestId) return;
    playerData.value = playerRes.status === 'fulfilled' ? playerRes.value.data : null;
    earnedDegrees.value = degreesRes.status === 'fulfilled' ? (degreesRes.value.data || []) : [];
    careerData.value = careerRes.status === 'fulfilled'
      ? (careerRes.value.data || { events: [], monthly: [], song_ranking_records: [] })
      : { events: [], monthly: [], song_ranking_records: [] };
  } catch (error) {
    if (reqId !== activeRequestId) return;
    console.error('获取玩家数据失败:', error);
    playerData.value = null;
  } finally {
    if (reqId === activeRequestId) {
      isLoading.value = false;
    }
  }
};

const sortedCards = computed(() => {
  if (!playerData.value || !playerData.value.enriched_cards) return null;
  const cards = playerData.value.enriched_cards;
  if (cards.length !== 5) return cards;
  return [cards[3], cards[1], cards[0], cards[2], cards[4]];
});

watch(() => route.params.uid, (newUid) => {
  if (newUid) {
    inputUid.value = newUid;
    fetchPlayerData(newUid);
  } else {
    activeRequestId++;
    isLoading.value = false;
    inputUid.value = '';
    searchedUid.value = '';
    playerData.value = null;
    earnedDegrees.value = [];
    careerData.value = { events: [], monthly: [], song_ranking_records: [] };
  }
}, { immediate: true });
</script>
