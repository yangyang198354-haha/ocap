<template>
  <view>
    <view role="button" hover-class="pressed" @click="open=true">
      <slot><view class="link">{{ label }}</view></slot>
    </view>
    <page-container :show="open" position="bottom" round @afterleave="open=false" @clickoverlay="open=false">
      <view class="invite-sheet">
        <view class="card-head"><text class="title">邀请加入</text><text @click="open=false">关闭</text></view>
        <view class="choice" @click="go('owner')">
          <image class="choice-icon" :src="'/static/me/' + theme.current + '-home.svg'"/>
          <view class="copy"><view class="title">邀请其他业主</view><view class="muted">分享给邻居，由对方自行关联房屋</view></view>›
        </view>
        <view class="choice" @click="go('resident')">
          <image class="choice-icon" :src="'/static/me/' + theme.current + '-people.svg'"/>
          <view class="copy"><view class="title">邀请同住人</view><view class="muted">邀请家人或同住人员，申请后由您确认</view></view>›
        </view>
        <button class="btn btn--secondary" @click="open=false">取消</button>
      </view>
    </page-container>
  </view>
</template>
<script setup>
import { ref } from 'vue'
import { useThemeStore } from '@/store/theme'
const theme = useThemeStore()
defineProps({label:{type:String,default:'邀请加入'}})
const open=ref(false)
function go(kind){
  open.value=false
  uni.navigateTo({url:'/pages/invite/index?kind='+kind})
}
</script>
<style scoped>
.invite-sheet{background:var(--surface);color:var(--text);padding:24px 18px calc(22px + env(safe-area-inset-bottom));text-align:left;font-size:14px}
.choice{display:flex;align-items:center;gap:12px;padding:19px 12px;border:1px solid var(--line);border-radius:18px;margin:15px 0}
.choice-icon{width:26px;height:26px;background:var(--surface-tint);border-radius:14px;padding:10px}
.copy{flex:1}.copy .muted{margin-top:5px;font-size:12px}
</style>
