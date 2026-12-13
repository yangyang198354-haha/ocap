<template>
  <view class="list-item">
    <view class="row">
      <text :class="{ link: comment.author?.id }" @click="openProfile(comment.author?.id)">{{ comment.author?.name || '未署名' }}</text>
      <text class="muted">{{ formatDateTime(comment.created_at) }}</text>
    </view>
    <view class="comment-copy" v-if="comment.reply_to">回复 <text class="link" @click="openProfile(comment.reply_to.id)">{{ comment.reply_to.name }}</text></view>
    <view class="comment-copy">{{ comment.body }}</view>
    <view class="row">
      <button class="btn btn--compact btn--secondary" :disabled="liking" @click="$emit('like', comment)">{{ comment.liked ? '已点赞' : '点赞' }} {{ comment.like_count }}</button>
      <button class="btn btn--compact btn--secondary" @click="$emit('reply', comment)">回复</button>
    </view>
  </view>
</template>

<script setup>
import { formatDateTime } from '@/utils/labels'
defineProps({ comment: { type: Object, required: true }, liking: Boolean })
defineEmits(['like', 'reply'])

function openProfile(id) {
  if (id) uni.navigateTo({ url: '/pages/account/user?id=' + id })
}
</script>

<style scoped>
.comment-copy { white-space: pre-wrap; overflow-wrap: anywhere; margin: 6px 0; }
</style>
