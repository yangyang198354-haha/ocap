<template>
  <view :class="{ 'maple-paused': paused, 'maple-terminal': theme === 'terminal' }" aria-hidden="true">
    <view class="maple-blade">
      <image class="maple-image" :src="'/static/login/' + theme + '-maple.png'" mode="scaleToFill" />
      <view v-for="branch in mapleBranches" :key="branch" class="maple-pulse" :class="'vein-' + branch" />
    </view>
  </view>
</template>

<script setup>
defineProps({ theme: { type: String, required: true }, paused: Boolean })
const mapleBranches = ['stem', 'center', 'east', 'west', 'fork', 'tip', 'lower-east', 'lower-west']
</script>

<style src="../theme/welcome-maple.css"></style>
