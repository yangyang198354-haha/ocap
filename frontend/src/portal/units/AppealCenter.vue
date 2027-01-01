<!-- MOD-170 / IFC-392a：房屋关联申请下的“申请关联房屋”和“我的申请”页签。 -->
<template>
  <div>
    <PageHead :title="PORTAL_USER_TITLES.verification" />
    <div class="card">
    <el-tabs v-model="tab">
      <el-tab-pane label="申请关联房屋" name="appeal">
        <UnitsAppeal ref="appealRef" :prefill="prefill" @submitted="onSubmitted" />
      </el-tab-pane>
      <el-tab-pane label="我的申请" name="mine">
        <UnitsMyAppeals @resubmit="onResubmit" />
      </el-tab-pane>
    </el-tabs>
    </div>
  </div>
</template>

<script setup>
import PageHead from '@/shared/PageHead.vue'
import { PORTAL_USER_TITLES } from '@/layout/menus'
import { reactive, ref } from 'vue'
import UnitsAppeal from './UnitsAppeal.vue'
import UnitsMyAppeals from './UnitsMyAppeals.vue'

const props = defineProps({ initialTab: { type: String, default: 'appeal' } })
const tab = ref(props.initialTab === 'mine' ? 'mine' : 'appeal')
const appealRef = ref(null)
const prefill = reactive({ unitId: null, ownerName: '', previousAppealId: null, nonce: 0 })

function onSubmitted() {
  tab.value = 'mine'
}

function onResubmit(row) {
  prefill.unitId = row.unit?.unit_id || null
  prefill.ownerName = row.owner_name || ''
  prefill.previousAppealId = row.id
  prefill.nonce += 1
  tab.value = 'appeal'
}
</script>
