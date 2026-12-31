<!-- MOD-122：手机号页，绑定与更换合一（自 Me.vue 原 49-74、196-243 行迁移；按 profile.phone 空/非空互斥） -->
<template>
  <div class="page">
    <PageHead v-if="!mobile" title="绑定手机" />
    <p v-if="mobile && loading" role="status">加载中…</p>
    <p v-else-if="mobile && failure" role="alert">{{ failure }} <el-button @click="loadProfile">重试</el-button></p>
    <div v-else-if="mobile && finished" class="card">
      <h2>手机已绑定</h2><p>{{ profile.phone }}</p>
      <el-button @click="finished=false">继续管理</el-button>
    </div>
    <div v-else-if="!profile.phone" class="card">
      <p class="muted">仅微信登录的账号需要先绑定手机号才能做业主身份核验、注销等操作。若该手机号已注册，两个账号将合并（以该手机号原账号为主）。</p>
      <div class="row">
        <el-input v-model="bind.phone" @input="bind.code=''" placeholder="手机号" inputmode="tel" maxlength="11" style="max-width: 180px" />
        <el-button @click="sendBindCode">发送验证码</el-button>
        <el-input v-model="bind.code" placeholder="验证码" inputmode="numeric" autocomplete="one-time-code" maxlength="6" style="max-width: 140px" />
        <el-button type="primary" :loading="saving" @click="bindPhone">绑定</el-button>
      </div>
    </div>

    <div class="card" v-else>
      <template v-if="mobile">
        <div class="community-line"><b>{{ second?'填写新手机号':'填写原手机号' }}</b><small>换绑 · {{ second?'2 / 2':'1 / 2' }}</small></div>
        <el-progress :percentage="second?100:50" :show-text="false" />
        <p class="muted">{{ second?'若新手机号已注册，将合并账号，以新手机号原账号为主，身份取高。':'需要原手机号和新手机号各自的验证码，提交时一并核验。' }}</p>
      </template>
      <p v-else class="muted">需要原手机号和新手机号各自的验证码。新手机号若已属于其他账号，两个账号将合并（以新手机号原账号为主，身份取高）。</p>
      <div v-show="!mobile || !second" class="row">
        <el-input v-model="change.oldPhone" @input="change.oldCode=''" placeholder="原手机号" inputmode="tel" maxlength="11" style="max-width: 160px" />
        <el-button @click="sendChangeCode(change.oldPhone)">发送原号验证码</el-button>
        <el-input v-model="change.oldCode" placeholder="原号验证码" inputmode="numeric" autocomplete="one-time-code" maxlength="6" style="max-width: 140px" />
        <el-button v-if="mobile" type="primary" :disabled="change.oldPhone.length!==11 || change.oldCode.length!==6" @click="second=true">下一步</el-button>
      </div>
      <div v-show="!mobile || second" class="row" style="margin-top: 8px">
        <el-input v-model="change.newPhone" @input="change.newCode=''" placeholder="新手机号" inputmode="tel" maxlength="11" style="max-width: 160px" />
        <el-button @click="sendChangeCode(change.newPhone)">发送新号验证码</el-button>
        <el-input v-model="change.newCode" placeholder="新号验证码" inputmode="numeric" autocomplete="one-time-code" maxlength="6" style="max-width: 140px" />
        <el-button v-if="mobile" :disabled="saving" @click="second=false">上一步</el-button>
        <el-button type="primary" :loading="saving" @click="changePhone">更换</el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, ref } from 'vue'
const mobile = inject('mobileAccount', ref(false))
const second = ref(false), finished = ref(false), saving = ref(false)
import PageHead from '@/shared/PageHead.vue'
import { onMounted, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { meApi } from '@/shared/api'
import { SMS_CODE_SENT } from '../../../../shared/sms.mjs'
import { useAuthStore } from '@/stores/auth'
import { errorText } from '@/shared/format'
import { useProfile } from './useProfile'

const auth = useAuthStore()
const router = useRouter()
const { profile, loadProfile, loading, failure } = useProfile()
const bind = reactive({ phone: '', code: '' })
const change = reactive({ oldPhone: '', newPhone: '', oldCode: '', newCode: '' })

onMounted(loadProfile)

async function sendCode(purpose, target) {
  try {
    await meApi.sendCode(purpose, target)
    ElMessage.success(SMS_CODE_SENT)
  } catch (e) {
    ElMessage.error(errorText(e))
  }
}

const sendBindCode = () => sendCode('BIND_PHONE', bind.phone)
const sendChangeCode = (phone) => sendCode('CHANGE_PHONE', phone)

// 合并成功时旧令牌已失效，换用返回的新令牌（IFC-071/072）
async function afterPhoneChange(result) {
  if (result.merged && result.token) {
    auth.setAuth(result.token, null)
    ElMessage.success('账号已合并，已切换到主账号')
  } else {
    ElMessage.success('手机号已更新')
  }
  await auth.fetchMe().catch(() => null)
  await loadProfile()
  second.value=false
  finished.value=true
  // 首次绑定手机号匹配到清册专有部分：进入"认证产权"页由用户确认（REQ-FUNC-233/234）
  if (!result.merged && result.registry_match?.pending) router?.push('/units/pick')
}

async function bindPhone() {
  if (saving.value) return
  saving.value=true
  try {
    await afterPhoneChange(await meApi.bindPhone(bind.phone, bind.code))
    Object.assign(bind, { phone: '', code: '' })
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { saving.value=false }
}

async function changePhone() {
  if (saving.value) return
  saving.value=true
  try {
    await afterPhoneChange(await meApi.changePhone(change.oldPhone, change.newPhone, change.oldCode, change.newCode))
    Object.assign(change, { oldPhone: '', newPhone: '', oldCode: '', newCode: '' })
  } catch (e) {
    ElMessage.error(errorText(e))
  } finally { saving.value=false }
}
</script>
