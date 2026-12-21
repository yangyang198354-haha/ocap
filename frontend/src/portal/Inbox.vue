<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useInboxStore } from '@/stores/inbox'
import UiIcon from './UiIcon.vue'
import InboxList from './InboxList.vue'

const props = defineProps({ bell: Boolean })
const route = useRoute()
const auth = useAuthStore()
const store = useInboxStore()
const box = computed(() => store.inbox)
const root = ref()
const trigger = ref()
const popup = ref(false)
const expanded = ref(false)
const filter = ref('all')
const category = ref('all')

function showAll(key = 'all') {
  category.value = key
  popup.value = false
  expanded.value = true
}
function toggle() {
  popup.value = !popup.value
  if (popup.value) store.refresh()
}
function outside(e) {
  if (!root.value?.contains(e.target)) popup.value = false
}
function escape(e) {
  if (e.key === 'Escape' && popup.value) {
    popup.value = false
    trigger.value?.focus()
  }
}
watch(() => route?.fullPath, () => { popup.value = expanded.value = false })
watch(box, ({ groups }) => {
  for (const key of [filter, category]) if (!groups.some(g => g.key === key.value)) key.value = 'all'
})
onMounted(() => {
  if (!props.bell) return
  document.addEventListener('pointerdown', outside)
  document.addEventListener('keydown', escape)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', outside)
  document.removeEventListener('keydown', escape)
})
</script>

<template>
  <div v-if="bell" ref="root" class="inbox inbox-bell">
    <button class="inbox-trigger" ref="trigger" :aria-label="'消息中心，待办 ' + box.total + ' 条'"
            :aria-expanded="popup" @click="toggle">
      <UiIcon name="bell" /><b v-if="box.total">{{ box.total > 99 ? '99+' : box.total }}</b>
    </button>
    <div v-if="popup" class="inbox-popover" aria-label="消息中心">
      <header><strong>消息中心</strong><small>共 {{ box.total }} 项待办</small></header>
      <button class="inbox-group" v-for="g in box.groups.slice(1)" :key="g.key"
              @click="showAll(g.key)" :style="{ '--ink': g.color }">
        <span class="inbox-tag"><UiIcon :name="g.icon" /></span>{{ g.name }}<b>{{ g.count }}</b> ›
      </button>
      <button v-if="box.total" class="inbox-all" @click="showAll()">查看全部待办 →</button>
      <p v-else-if="!store.failed" class="inbox-empty">{{ store.loading ? '正在加载…' : '暂无待处理事项' }}</p>
      <button v-if="store.failed" class="inbox-all" @click="store.refresh(true)">部分待办加载失败，重试</button>
      <router-link v-if="auth.isCommittee" class="inbox-workbench" to="/workbench" @click="popup = false">我的工作台 →</router-link>
    </div>
  </div>
  <section v-else-if="box.total || store.failed" class="panel inbox-panel inbox" aria-label="我的待办">
    <header>
      <UiIcon name="task" /><h3 class="title">我的待办</h3><span class="inbox-count">{{ box.total }}</span>
      <div class="inbox-tabs" v-if="box.total">
        <button v-for="g in box.groups" :key="g.key" :aria-pressed="filter === g.key"
                @click="filter = g.key">{{ g.label }} {{ g.count }}</button>
      </div>
      <button v-if="box.total" class="inbox-more" @click="showAll()">查看全部 →</button>
    </header>
    <InboxList :items="box.list" :filter="filter" :limit="3" />
    <button v-if="store.failed" class="inbox-all" @click="store.refresh(true)">部分待办加载失败，重试</button>
  </section>
  <el-dialog v-if="expanded" v-model="expanded" :title="'全部待办 · ' + box.total"
             width="min(840px, 94vw)" top="10vh" append-to-body class="inbox-dialog">
    <div class="inbox">
      <div class="inbox-tabs">
        <button v-for="g in box.groups" :key="g.key" :aria-pressed="category === g.key"
                @click="category = g.key">{{ g.label }} {{ g.count }}</button>
      </div>
      <InboxList :items="box.list" :filter="category" @open="expanded = false" />
      <p v-if="!box.total" class="inbox-empty">暂无待处理事项</p>
    </div>
  </el-dialog>
</template>

<style src="./inbox.css"></style>
