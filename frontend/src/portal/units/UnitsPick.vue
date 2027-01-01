<!-- MOD-137：房屋关联申请（仅业主；同住人申请已迁至 UnitsApplications，ADR-134） -->
<template>
  <div>
    <PageHead title="房屋关联申请" />
    <RegistryMatchPanel />
    <div class="card">
      <p class="muted">请选择房屋并填写本人姓名，系统将使用您的姓名和已绑定的手机号尝试自动关联房屋。</p>
      <UnitCascader v-model="pickedUnitId" />
      <div class="row" style="margin-top: 10px">
        <span>您本人的姓名</span>
        <el-input v-model="certifyName" maxlength="64" placeholder="请输入本人姓名" style="width: 360px" aria-label="您本人的姓名" />
      </div>
      <div class="row" style="margin-top: 10px">
        <el-button type="primary" :disabled="!pickedUnitId" @click="certify">确认关联</el-button>
      </div>
      <p class="muted">如无法自动关联或未绑定手机号，可前往<router-link to="/units/appeal">「房屋关联申请」</router-link>，填写产权人姓名并提交证明材料申请人工审核。</p>
      <p class="muted">如需申请成为同住人，请前往<router-link to="/units/applications">「同住信息」</router-link>。</p>
    </div>
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { unitApi } from '@/shared/api'
import { errorText } from '@/shared/format'
import { ROLE_LABELS } from '@/shared/labels'
import { useAuthStore } from '@/stores/auth'
import { useHousingStore } from '@/stores/housing'
import UnitCascader from '../parts/UnitCascader.vue'
import RegistryMatchPanel from '../parts/RegistryMatchPanel.vue'

const router = useRouter()
const auth = useAuthStore()
const store = useHousingStore()
const pickedUnitId = ref(null)
const certifyName = ref('')

async function certify() {
  const name = certifyName.value.trim()
  if (!name) return ElMessage.warning('请输入姓名')
  try {
    const result = await unitApi.certify(pickedUnitId.value, name)
    ElMessage.success(`房屋关联成功，身份：${ROLE_LABELS[result.role] || result.role}`)
    await auth.fetchMe()
    await store.refresh()
  } catch (e) {
    if (e?.code === 'OWNER_NOT_MATCHED') {
      // 只把姓名带入申诉页，不带房屋（UnitCascader 无法回显所选楼栋/单元，OQ-B03）；不显示任何清册信息（AC-201-02）
      store.setPrefillOwnerName(name)
      ElMessage.warning('当前信息暂无法自动关联该房屋。您可以检查填写的信息，或提交相关证明材料申请人工审核。')
      router.push('/units/appeal')
      return
    }
    ElMessage.error(errorText(e))
  }
}
</script>
