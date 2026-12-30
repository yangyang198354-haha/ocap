<template>
  <img class="work-sky" :src="images['../../../../miniprogram/static/me/'+theme.current+'.jpg']" alt="">
</template>
<script setup>
import { useThemeStore } from '@/theme/store'
const theme=useThemeStore()
const images=import.meta.glob('../../../../miniprogram/static/me/*.jpg',{eager:true,query:'?no-inline',import:'default'})
</script>
<style scoped>
.work-sky { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; mask-image:linear-gradient(90deg,transparent 35%,black); z-index:-2 }
</style>
