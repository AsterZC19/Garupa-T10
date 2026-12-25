<template>
  <div class="relative inline-block bg-md-surface-high rounded-[10%]" :style="{ width: size + 'px', height: size + 'px' }">
    <img
      :src="cardImageUrl"
      class="absolute inset-0 w-full h-full object-cover rounded-[10%]"
      @error="handleError"
    />
    
    <img
      v-if="frameUrl"
      :src="frameUrl"
      class="absolute inset-0 w-full h-full pointer-events-none"
    />

    <img
      v-if="attributeIconUrl"
      :src="attributeIconUrl"
      class="absolute top-[2%] right-[2%] w-[25%] h-[25%] pointer-events-none"
    />

    <img
      v-if="bandIconUrl"
      :src="bandIconUrl"
      class="absolute top-[2%] left-[2%] w-[25%] h-[25%] pointer-events-none"
    />

    <div class="absolute bottom-[5%] left-[5%] flex flex-col-reverse space-y-reverse space-y-[-0%] pointer-events-none">
      <img
        v-for="i in rarity"
        :key="i"
        :src="starUrl"
        class="w-[26%] h-auto"
      />
    </div>

    <div v-if="limitBreakRank > 0" class="absolute top-[28%] right-[2%] flex flex-col items-end pointer-events-none">
       <div class="relative flex items-center justify-center w-[25%] h-[25%]">
          <img src="https://bestdori.com/res/icon/master.svg" class="w-full h-full" />
          <span class="absolute text-[10px] font-bold text-white tabular-nums [text-shadow:0_1px_2px_rgba(0,0,0,0.9),0_0_2px_rgba(0,0,0,0.9)]">{{ limitBreakRank }}</span>
       </div>
    </div>

    <div v-if="skillLevel" class="absolute top-[72%] right-[2%] flex flex-col items-end pointer-events-none">
      <div class="bg-slate-900/85 px-1 py-0.5 rounded-[3px] border border-white/40 shadow-sm flex items-center justify-center w-[50%] h-[50%]">
        <span class="text-[10px] font-bold text-amber-300 tabular-nums leading-none">{{ skillLevel }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue';

const props = defineProps({
  cardId: [Number, String],
  isTrained: Boolean,
  rarity: {
    type: Number,
    default: 0
  },
  attribute: String,
  bandId: [Number, String],
  resourceSetName: String,
  ripId: String,
  skillLevel: Number,
  limitBreakRank: Number,
  size: {
    type: Number,
    default: 80
  }
});

const cardImageUrl = computed(() => {
  const trainingString = props.isTrained ? '_after_training' : '_normal';
  if (!props.resourceSetName || !props.ripId) {
     return `https://bestdori.com/res/card/icon/${props.cardId}${trainingString}.png`;
  }
  return `https://bestdori.com/assets/jp/thumb/chara/card00${props.ripId}_rip/${props.resourceSetName}${trainingString}.png`;
});

const frameUrl = computed(() => {
  if (!props.rarity) return null;
  if (props.rarity === 1) {
    return `https://bestdori.com/res/image/card-1-${props.attribute}.png`;
  }
  return `https://bestdori.com/res/image/card-${props.rarity}.png`;
});

const attributeIconUrl = computed(() => {
  if (!props.attribute) return null;
  return `https://bestdori.com/res/icon/${props.attribute}.svg`;
});

const bandIconUrl = computed(() => {
  if (!props.bandId) return null;
  return `https://bestdori.com/res/icon/band_${props.bandId}.svg`;
});

const starUrl = computed(() => {
  return props.isTrained 
    ? 'https://bestdori.com/res/icon/star_trained.png'
    : 'https://bestdori.com/res/icon/star.png';
});

const handleError = (e) => {
  if (e.target.src.includes('/assets/jp/thumb/')) {
    const trainingString = props.isTrained ? '_after_training' : '_normal';
    e.target.src = `https://bestdori.com/res/card/icon/${props.cardId}${trainingString}.png`;
  } else if (props.isTrained && e.target.src.includes('_after_training')) {
    e.target.src = `https://bestdori.com/res/card/icon/${props.cardId}_normal.png`;
  }
};
</script>
