<template>
  <view v-if="profile.maple_id" class="maple-id">
    <view class="maple-row">
      <text>红枫号</text>
      <text class="value" selectable>{{ profile.maple_id }}</text>
      <text class="link" role="button" @click="copy">复制</text>
      <text v-if="!locked" class="link" role="button" @click="editing = !editing">{{ editing ? '收起' : '修改' }}</text>
    </view>
    <view v-if="locked" class="ui-help">{{ profile.maple_edit_after.slice(0,10) }} 起可再次修改</view>
    <view v-if="editing" class="editor wb">
      <view class="ui-label">修改红枫号</view>
      <input class="field" maxlength="20" :value="value" placeholder="输入新红枫号" :disabled="saving" @input="change" />
      <view class="ui-help">6～20 个字符，字母开头，可用字母、数字、下划线和短横线。自动转为小写。修改后 180 天内不能再次修改。</view>
      <view :class="available ? 'ui-help' : 'ui-error'" role="status">{{ message }}</view>
      <template v-if="profile.phone">
        <view class="ui-help">用已绑定的手机验证身份</view>
        <view class="row">
          <input class="field verification" type="number" maxlength="6" placeholder="短信验证码" :value="code" @input="code = numericInput($event)" />
          <CodeButton purpose="MAPLE_CHANGE" label="获取验证码" :disabled="!available || saving" @error="issue = $event" />
        </view>
      </template>
      <view v-else class="ui-help">将使用当前绑定的微信验证身份</view>
      <view v-if="issue" class="ui-error">{{ issue }}</view>
      <button class="wb-button main mt-16" :disabled="saving || !available || (!!profile.phone && code.length !== 6)" @click="confirmChange">确认修改</button>
      <button class="wb-button" :disabled="saving" @click="editing = false">取消</button>
    </view>
  </view>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { copyText } from '@/utils/permissions'
import { http } from '@/utils/http'
import { numericInput } from '@/utils/sms'
import CodeButton from './CodeButton.vue'

const props = defineProps({ profile: { type: Object, required: true } })
const emit = defineEmits(['saved'])
const locked = computed(() => Date.parse(props.profile.maple_edit_after) > Date.now())
const editing = ref(false)
const saving = ref(false)
const value = ref('')
const code = ref('')
const message = ref('')
const issue = ref('')
const available = ref(false)
let timer
let generation = 0
function copy() {
  copyText(props.profile.maple_id)
}
function invalidate() {
  generation++
  clearTimeout(timer)
  available.value = false
  issue.value = message.value = ''
}
onBeforeUnmount(invalidate)
watch(editing, () => {
  invalidate()
  value.value = code.value = ''
})
function change(event) {
  invalidate()
  const id = value.value = (event.detail?.value ?? event.target.value).trim().toLowerCase()
  if (!/^[a-z][a-z0-9_-]{5,19}$/.test(id)) {
    message.value = '请按上述格式输入'
    return
  }
  const request = generation
  message.value = '正在检查…'
  timer = setTimeout(async () => {
    try {
      const result = await http.get('/me/maple-id', { maple_id: id })
      if (request !== generation) return
      available.value = result.available
      message.value = available.value ? '该红枫号可用' : '该红枫号不可用'
    } catch (e) {
      if (request === generation) message.value = e.message
    }
  }, 500)
}
function confirmChange() {
  if (!available.value || saving.value || locked.value) return
  saving.value = true
  const maple_id = value.value
  uni.showModal({
    title: '确认修改红枫号？',
    content: '新红枫号为 ' + maple_id + '。原红枫号将失效，180 天内不能再次修改。',
    success: async ({ confirm }) => {
      try {
        if (!confirm) return
        const proof = props.profile.phone ? { code: code.value } : await new Promise((resolve, reject) => {
          uni.login({ provider: 'weixin', success: r => resolve({ wx_code: r.code }), fail: () => reject(new Error('微信验证失败，请重试')) })
        })
        const result = await http.put('/me/maple-id', { maple_id, ...proof })
        emit('saved', result)
        editing.value = false
        uni.showToast({ title: '红枫号已修改' })
      } catch (e) { issue.value = e.message }
      finally { saving.value = false }
    },
    fail: () => { saving.value = false }
  })
}
</script>

<style scoped>
.maple-id { padding: 0 12px; color:var(--text); font-size: 14px; }
.maple-row { display:flex; align-items:center; flex-wrap:wrap; gap:8px; }
.value { flex:1; font-weight:600; overflow-wrap:anywhere; }
.link { line-height:44px; color:var(--accent-text); }
.editor { padding:12px 0; }
.verification { flex:1; min-width:0; }
</style>
