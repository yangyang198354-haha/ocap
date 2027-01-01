<template>
  <div class="personal-stack">
    <div v-if="mobile" class="guide-progress">
      <div v-if="!resident">
        <span v-for="(label,i) in ['① 选择房屋','② 确认信息','③ 申请结果']" :key="label" :aria-current="(complete ? 3 : step)===i+1 ? 'step':undefined">{{ label }}</span>
      </div>
      <progress :max="resident ? 2 : 3" :value="complete ? 3 : step" aria-label="申请进度" />
    </div>
    <PageHead v-if="!mobile" title="房屋关联申请">
      <router-link :to="records">我的申请 ›</router-link>
    </PageHead>
    <section v-if="complete" class="personal-panel personal-empty personal-enter" role="status">
      <UiIcon name="check" class="personal-success" />
      <h2>{{ complete }}</h2>
      <InviteButton v-if="!resident && !manual" label="邀请邻居或家人加入" />
      <p>{{ selected?.specific_part }}</p>
      <div class="row"><router-link to="/units">{{ mobile ? '查看我的房屋' : '回到我的家' }}</router-link>
        <router-link v-if="resident || manual" :to="records">{{ mobile ? '查看申请记录' : '查看我的申请 ›' }}</router-link>
      </div>
    </section>
    <div v-else class="personal-split">
      <aside v-if="!mobile" class="personal-panel">
        <h2>申请进度</h2>
        <ol class="personal-steps">
          <li v-for="(label,i) in steps" :key="label" :aria-current="i===step?'step':undefined" :class="{done:i<step}">
            <b>{{ i<step?'✓':i+1 }}</b>{{ label }}
          </li>
        </ol>
        <small class="muted">{{ resident?'由房屋产权业主确认申请。':'如无法自动关联房屋，可提交证明材料申请人工审核。' }}</small>
      </aside>
      <div class="personal-stack">
        <router-link v-if="mobile" :to="records">申请记录 ›</router-link>
        <RegistryMatchPanel v-if="!resident && step===1" @resolved="resolved" />
        <section class="personal-panel personal-stack">
          <h2 v-if="mobile">{{ step===1 ? (resident?'① 选择房屋':'选择房屋') : resident?'② 确认同住申请':'确认信息' }}</h2>
          <h2 v-else>{{ ['请选择你与房屋的关系','选择需要关联的房屋',resident?'填写同住申请':'确认信息','核对申请信息'][step] }}</h2>
          <div class="personal-options personal-enter" v-if="step===0">
            <button v-for="(label,i) in roles" :key="label" :aria-pressed="resident===!!i" @click="choose(!!i)">
              <PersonalIcon :name="i?'people':'verify'" />
              <strong>我是{{ label }}</strong>
              <small>{{ i?'提交同住申请，等待产权业主确认。':'申请关联本人名下的房屋。' }}</small>
            </button>
          </div>
          <div v-if="step>=1" v-show="step===1" class="personal-enter">
            <UnitCascader v-model="unitId" @change="changeUnit" />
          </div>
          <div v-if="step>=1" v-show="step===2" class="personal-stack personal-enter">
            <span class="muted">{{ selected?.specific_part }}</span>
            <label>{{ manual ? '产权人姓名' : resident ? '申请人姓名' : '本人姓名' }}<el-input :disabled="busy" v-model="name" maxlength="64" :placeholder="manual ? '请输入产权人姓名' : '请输入真实姓名'" /></label>
            <template v-if="!resident">
              <div class="community-tabs">
                <button :disabled="busy" :aria-pressed="!manual" @click="manual=false">自动关联</button>
                <button :disabled="busy" :aria-pressed="manual" @click="manual=true">提交证明材料</button>
              </div>
              <UnitsAppeal v-if="manual && unitId" ref="appeal" :guided-unit="unitId" :guided-name="name" @submitted="complete='房屋关联申请已提交，等待管理员审核'" />
              <div v-else class="personal-hint"><template v-if="mobile">绑定手机 · {{ auth.me?.profile?.phone?.replace(/^(\d{3})\d{4}/,'$1****') || '未绑定' }}<br>请填写本人姓名，系统将使用您的姓名和已绑定的手机号尝试自动关联房屋。未绑定手机号时，可直接提交证明材料。</template>
                <template v-else>系统将使用您的姓名和已绑定的手机号尝试自动关联房屋。未绑定手机号时，可直接提交证明材料。</template>
                <router-link v-if="!auth.me?.profile?.phone" to="/me/phone">绑定手机号 ›</router-link>
              </div>
            </template>
          </div>
          <div v-if="step===3" class="personal-stack personal-enter">
            <div class="community-line">申请身份<b>{{ roles[Number(resident)] }}</b></div>
            <div class="community-line">房屋<b>{{ selected?.specific_part }}</b></div>
            <div class="community-line">申请人<b>{{ name.trim() }}</b></div>
            <div class="community-line">关联方式<b>{{ resident?'产权业主确认':manual?'管理员审核':'自动关联' }}</b></div>
            <small v-for="file in appeal?.staged || []" :key="file.id">{{ file.file.name }}</small>
            <el-checkbox v-model="confirmed">我已核对以上信息</el-checkbox>
          </div>
          <small v-if="mobile && resident && step===2">提交后，需等待产权业主确认。</small>
          <div class="row personal-controls">
            <el-button :disabled="busy" @click="back">{{ mobile && step===2 ? '重新选择' : step?'上一步':'返回我的家' }}</el-button>
            <el-button type="primary" :loading="busy" :disabled="step===3 && !confirmed" @click="next">
              {{ (mobile && step===2) || step===3 ? (resident || manual ? '提交申请':'确认关联') : '下一步' }}
            </el-button>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>
<script setup>
import PersonalIcon from '@/portal/parts/PersonalIcon.vue'
import InviteButton from '@/portal/InviteButton.vue'
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useHousingStore } from '@/stores/housing'
import { useAuthStore } from '@/stores/auth'
import { unitApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import PageHead from '@/shared/PageHead.vue'
import UiIcon from '../UiIcon.vue'
import UnitCascader from '../parts/UnitCascader.vue'
import RegistryMatchPanel from '../parts/RegistryMatchPanel.vue'
import UnitsAppeal from './UnitsAppeal.vue'

const props = defineProps({ mobile:Boolean })
const store = useHousingStore()
const auth = useAuthStore()
const router = useRouter()
const guide = useRoute().query.guide
const steps = ['选择身份','选择房屋','确认信息','提交确认']
const roles = ['产权业主','同住人']
const step = ref(['owner','resident'].includes(guide) ? 1 : 0)
const resident = ref(guide==='resident')
const manual = ref(false)
const unitId = ref(null)
const selected = ref(null)
const name = ref('')
const appeal = ref(null)
const confirmed = ref(false)
const busy = ref(false)
const complete = ref('')
const records = computed(() => resident.value ? '/units/applications?tab=records' : '/units/appeal?tab=mine')
function choose(value) {
  resident.value = value
  manual.value = false
}
function changeUnit(unit) {
  if (selected.value?.unit_id !== unit?.unit_id) manual.value = false
  selected.value = unit
  confirmed.value = false
}
function back() {
  if (props.mobile && step.value===1) {
    if (window.history.state?.back?.startsWith('/units/pick?guide=1')) return router.back()
    return router.replace('/units/pick?guide=1')
  }
  if (!step.value) return router.push('/units')
  if (step.value===1) { unitId.value = null; selected.value = null }
  confirmed.value = false
  step.value--
}
function resolved(result) {
  if (result?.succeeded) complete.value = '已关联 '+result.succeeded+' 处房屋'
}
async function next() {
  if (busy.value) return
  if (step.value===1 && !unitId.value) return ElMessage.warning('请选择到具体户')
  if (step.value===2) {
    if (!name.value.trim()) return ElMessage.warning(manual ? '请输入产权人姓名' : '请填写本人实名')
    if (manual.value && !appeal.value?.staged.length) return ElMessage.warning('请至少选择 1 份房屋证明材料')
  }
  if (props.mobile && step.value===2) {
    if (!resident.value && !manual.value && !auth.me?.profile?.phone) return ElMessage.warning('请先绑定手机号或提交证明材料')
  } else {
    if (step.value<3) { step.value++; return }
    if (!confirmed.value) return
  }
  busy.value = true
  try {
    if (manual.value) return await appeal.value.submitAppeal()
    if (resident.value) {
      await unitApi.createResidentApplication({unit_id:unitId.value,applicant_name:name.value.trim()})
      complete.value = '申请已提交，等待产权业主确认'
    } else {
      await unitApi.certify(unitId.value,name.value.trim())
      complete.value = '房屋关联成功'
    }
    await Promise.all([auth.fetchMe(),store.refresh()]).catch(() => ElMessage.warning('操作成功，请刷新查看最新状态'))
  } catch (e) {
    if (e?.code==='OWNER_NOT_MATCHED') {
      manual.value = true
      step.value = 2
      confirmed.value = false
      ElMessage.warning('当前信息暂无法自动关联该房屋。您可以检查填写的信息，或提交相关证明材料申请人工审核。')
    } else ElMessage.error(errorText(e))
  } finally { busy.value = false }
}
</script>

<style scoped>
.guide-progress div { display:flex; justify-content:space-between; color:var(--muted); font-size:clamp(12px,3.5vw,15px) }
.guide-progress [aria-current] { color:var(--accent-text); font-weight:700 }
.guide-progress progress { display:block; margin-top:10px; height:7px; width:100%; accent-color:var(--accent) }
</style>
