<template>
  <el-drawer v-model="open" append-to-body destroy-on-close size="min(540px, 100%)"
             class="registry-drawer" :title="title" :before-close="beforeClose">
    <div class="sheet">
      <div v-if="unit" class="identity">{{ unit.specific_part }}</div>
      <h3>专有部分</h3>
      <div class="fields">
        <label v-for="[key, label] in fields" :key="key">
          {{ label }}<span v-if="!reading && required(key)" class="required"> *</span>
          <strong v-if="reading">{{ key === 'unit_type' ? typeLabel(form[key]) : (form[key] || '—') }}</strong>
          <el-select v-else-if="key === 'unit_type'" v-model="form.unit_type" aria-label="类型" placeholder="选择类型">
            <el-option v-for="item in UNIT_TYPES" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
          <el-input v-else v-model="form[key]" :aria-label="label" :maxlength="key === 'area' ? 16 : 32"
                    :placeholder="required(key) ? '必填' : '选填'" />
        </label>
      </div>
      <h3>业主信息 <small>{{ owners.length }} 位</small></h3>
      <RegistryContacts v-if="reading" :owners="unit.owners" />
      <template v-else>
        <p class="muted">同一业主有多个手机号时，用分号、逗号或空格分隔。</p>
        <div v-for="(owner, index) in owners" :key="owner.key" class="owner">
          <label>业主姓名
            <el-input v-model="owner.name" maxlength="64" :aria-label="'业主姓名 ' + (index + 1)" placeholder="业主姓名" />
          </label>
          <label>手机号
            <el-input v-model="owner.phones" type="textarea" :autosize="{ minRows: 1, maxRows: 5 }"
                      :aria-label="'手机号 ' + (index + 1)" placeholder="可稍后补充" />
          </label>
          <el-button link type="danger" :aria-label="'移除业主 ' + (index + 1)" @click="owners.splice(index, 1)">移除</el-button>
        </div>
        <el-button plain @click="addOwner()">＋ 添加业主</el-button>
      </template>
      <div v-if="reading" class="danger-zone">
        <el-button type="danger" plain :loading="busy" @click="remove">删除专有部分</el-button>
      </div>
    </div>
    <template #footer>
      <p v-if="error" role="alert" class="problem">{{ error }}</p>
      <el-button :disabled="busy" @click="beforeClose()">关闭</el-button>
      <el-button v-if="reading" type="primary" :disabled="busy" @click="reading = false">编辑资料</el-button>
      <el-button v-else type="primary" :loading="busy" @click="save">保存</el-button>
    </template>
  </el-drawer>
</template>

<script setup>
import { computed, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { admin } from '@/shared/api'
import { confirmDanger } from '@/shared/confirm'
import { errorText } from '@/shared/format'
import { UNIT_TYPES, typeLabel } from './registry'
import RegistryContacts from './RegistryContacts.vue'

const emit = defineEmits(['changed'])
const fields = [['building', '楼栋'], ['unit_no', '单元'], ['floor', '楼层'], ['room', '房号'], ['unit_type', '类型'], ['area', '面积（㎡）']]
const open = ref(false)
const busy = ref(false)
const reading = ref(false)
const error = ref('')
const form = ref({})
const owners = ref([])
const unit = ref(null)
const title = computed(() => reading.value ? '清册详情' : unit.value ? '编辑专有部分' : '新增专有部分')
let initial, initialOwners, sequence = 0

function required(key) {
  return key === 'building' || key === 'room' || (key === 'unit_type' && !unit.value)
    || (key === 'area' && form.value.unit_type === 'PARKING')
}

function addOwner(owner = {}) {
  owners.value.push({ key: ++sequence, id: owner.id, name: owner.name || '', phones: (owner.phones || []).join('；') })
}

function show(row = null, readonly = false) {
  unit.value = row
  reading.value = readonly
  error.value = ''
  form.value = Object.fromEntries(fields.map(([key]) => [key, String(row?.[key] ?? '')]))
  owners.value = []
  for (const owner of row?.owners || []) addOwner(owner)
  if (row && !owners.value.length) addOwner()
  initial = JSON.stringify(form.value)
  initialOwners = JSON.stringify(owners.value)
  open.value = true
}
defineExpose({ show })

async function beforeClose(done) {
  if (busy.value) return
  if (!reading.value && (initial !== JSON.stringify(form.value) || initialOwners !== JSON.stringify(owners.value))) {
    try {
      await ElMessageBox.confirm('尚有未保存的修改，关闭后将丢失。', '放弃修改？',
        { confirmButtonText: '放弃修改', cancelButtonText: '继续编辑' })
    } catch { return }
  }
  if (done) done()
  else open.value = false
}

async function save() {
  if (busy.value) return
  const data = Object.fromEntries(fields.map(([key]) => [key, form.value[key].trim()]))
  if (!data.building || !data.room) return error.value = '请填写楼栋与房号'
  if (!data.unit_type && !unit.value) return error.value = '请选择专有部分类型'
  if (!data.unit_type) delete data.unit_type
  if (data.unit_type === 'PARKING' && !data.area) return error.value = '车位须填写专有部分面积'
  if (!data.area) {
    if (unit.value) delete data.area
    else data.area = null
  }
  // 只修改房屋资料时不重写业主名单，避免重建手机号记录。
  if (initialOwners !== JSON.stringify(owners.value)) {
    data.owners = []
    for (const draft of owners.value) {
      const name = draft.name.trim()
      if (!name && !draft.id) return error.value = '新增业主必须填写姓名'
      const phones = draft.phones.split(/[;；,，\s]+/).filter(Boolean)
      data.owners.push({ id: draft.id, name: name || null, phones })
    }
  }
  await submit(() => unit.value ? admin.updateRegistryUnit(unit.value.id, data) : admin.createRegistryUnit(data),
    unit.value ? '已保存' : '已新增')
}

async function remove() {
  if (busy.value) return
  if (!(await confirmDanger('deleteUnit', { name: unit.value.specific_part }))) return
  await submit(() => admin.deleteRegistryUnit(unit.value.id), '已删除')
}

async function submit(request, message) {
  busy.value = true
  error.value = ''
  try {
    await request()
    ElMessage.success(message)
    open.value = false
    emit('changed')
  } catch (e) {
    error.value = errorText(e)
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.sheet { color:var(--text); font-size:14px; overflow-wrap:anywhere; }
.sheet h3 { font-size:17px; margin:22px 0 12px; }
.sheet h3:first-child { margin-top:0; }
small, label { font-size:13px; color:var(--muted); }
.identity { background:var(--glass); padding:14px; border-left:3px solid var(--accent); border-radius:var(--radius-sm); font-size:16px; font-weight:650; }
.fields, .owner { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; }
label { min-width:0; }
label > :is(strong,.el-select,.el-input,.el-textarea) { display:block; color:var(--text); width:100%; margin-top:6px; }
label > .el-input { display:flex; }
.owner { grid-template-columns:minmax(90px,1fr) minmax(132px,1.6fr) auto; gap:8px; align-items:end; margin-bottom:14px; }
.owner :deep(.el-textarea__inner) { font:14px/1.55 var(--mono); padding:10px; }
.owner .el-button { min-height:42px; }
.danger-zone { border-top:1px solid var(--line); padding-top:18px; margin-top:28px; }
.problem,.required { color:var(--danger); }
.problem { text-align:left; margin:0 0 10px; }
</style>
<style>
.registry-drawer.el-drawer { background:var(--surface); color:var(--text); }
.registry-drawer .el-drawer__header { color:var(--text); margin:0; padding:18px 20px; border-bottom:1px solid var(--line); }
.registry-drawer .el-drawer__footer { padding:14px 20px max(14px,env(safe-area-inset-bottom)); border-top:1px solid var(--line); }
</style>
