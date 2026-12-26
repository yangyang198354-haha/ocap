<template>
  <div class="page">
    <PageHead title="内容参数" />
    <div class="card">
      <div class="row settings-summary">
        <span>共 {{ items.length }} 项 · {{ items.filter(item => !item.confirmed).length }} 项待确认</span>
        <el-button type="primary" :loading="saving" :disabled="!items.length" @click="save">保存</el-button>
      </div>
      <el-table v-records="1020" :cell-style="recordCell" :cell-class-name="recordField"
                  :data="items" border>
        <el-table-column prop="key" label="参数" min-width="260">
          <template #default="{ row }">{{ row.key === interactionKey ? interactionLabel : row.key }}</template>
        </el-table-column>
        <el-table-column label="值" width="260">
          <template #default="{ row }">
            <el-switch v-if="row.type === 'bool'" v-model="row.value" :aria-label="row.key === interactionKey ? interactionLabel : row.key" />
            <el-input v-else-if="row.type === 'int'" v-model.number="row.value" />
            <el-input v-else-if="row.type === 'list'" :model-value="JSON.stringify(row.value)"
                      @update:model-value="row.value = parseList($event)" />
            <el-input v-else v-model="row.value" />
          </template>
        </el-table-column>
        <el-table-column label="缺省" width="160">
          <template #default="{ row }">{{ typeof row.default === 'boolean' ? (row.default ? '开启' : '关闭') : row.default }}</template>
        </el-table-column>
        <el-table-column label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="row.confirmed ? 'success' : 'warning'">{{ row.confirmed ? '已确认' : '待确认' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="note" label="说明" />
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { vRecords, recordCell, recordField } from './components/recordLayout'
import PageHead from '@/shared/PageHead.vue'
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { admin } from '@/shared/api'

const items = ref([])
const saving = ref(false)
const interactionKey = 'content.info.interaction_enabled'
const interactionLabel = '信息公开互动面板与计数'
function parseList(value) {
  try { return JSON.parse(value) } catch { return value }
}
async function load() {
  try { items.value = await admin.contentSettings() }
  catch (err) { ElMessage.error(err.message || '加载失败') }
}
async function save() {
  if (saving.value) return
  saving.value = true
  const values = Object.fromEntries(items.value.map((item) => [item.key, item.value]))
  try {
    items.value = await admin.updateContentSettings(values)
    ElMessage.success('已保存')
  } catch (err) {
    ElMessage.error(err.message || '保存失败')
  } finally { saving.value = false }
}
onMounted(load)
</script>
