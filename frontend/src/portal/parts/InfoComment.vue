<template>
  <div class="info-comment">
    <div class="info-comment-meta">
      <router-link :to="`/users/${comment.author.id}/profile`" class="info-comment-author">{{ comment.author.name }}</router-link>
      <template v-if="comment.reply_to">
        <span>回复</span>
        <router-link :to="`/users/${comment.reply_to.id}/profile`">{{ comment.reply_to.name }}</router-link>
      </template>
      <time :datetime="comment.created_at">{{ formatDateTime(comment.created_at) }}</time>
    </div>
    <p class="info-comment-text">{{ comment.body }}</p>
    <div class="info-comment-actions">
      <button type="button" class="info-action" @click="$emit('reply', comment)">回复</button>
      <button type="button" class="info-action" :aria-pressed="comment.liked" :disabled="liking" @click="$emit('like', comment)">
        {{ comment.liked ? '已点赞' : '点赞' }} {{ comment.like_count }}
      </button>
    </div>
    <slot />
  </div>
</template>

<script setup>
import { formatDateTime } from '@/shared/format'
defineProps({ comment: { type: Object, required: true }, liking: Boolean })
defineEmits(['reply', 'like'])
</script>
