<template>
  <div class="page">
    <PageHead title="收支类型管理" description="排序同步到 Web 和微信小程序。停用后不能再选用，历史单据保留原类型。" />
    <section class="card" v-loading="busy">
      <el-tabs v-model="direction" @tab-change="name = ''">
        <el-tab-pane label="支出类型" name="EXPENSE" />
        <el-tab-pane label="收入类型" name="INCOME" />
      </el-tabs>
      <form class="row" @submit.prevent="create">
        <el-input v-model="name" maxlength="32" placeholder="新类型名称" style="max-width:340px" />
        <el-button type="primary" native-type="submit" :disabled="busy || !name.trim()">新增类型</el-button>
        <el-button @click="load">刷新</el-button>
      </form>
      <p class="muted">共 {{ group.length }} 种，已启用 {{ enabled }} 种</p>
      <el-empty v-if="!busy && !group.length" description="暂无类型，可在上方新增" />
      <div class="row list-item" v-for="(item,i) in group" :key="item.id">
        <span class="category-order">{{ i + 1 }}</span><strong class="name">{{ item.name }}</strong>
        <el-tag :type="item.enabled?'success':'info'">{{ item.enabled?'启用中':'已停用' }}</el-tag>
        <el-button link :disabled="!i" @click="update(item,{move:'up'})">上移</el-button>
        <el-button link :disabled="i===group.length-1" @click="update(item,{move:'down'})">下移</el-button>
        <el-button :disabled="item.enabled && enabled===1" @click="toggle(item)">{{ item.enabled?'停用':'启用' }}</el-button>
      </div>
    </section>
  </div>
</template>
<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHead from '@/shared/PageHead.vue'
import { categoryApi } from '@/shared/api'
import { errorText } from '@/shared/format'
const items = ref([]), direction = ref('EXPENSE'), name = ref(''), busy = ref(false)
const group = computed(() => items.value.filter(row => row.direction === direction.value))
const enabled = computed(() => group.value.filter(row => row.enabled).length)
async function run(request) {
  if (busy.value) return
  busy.value = true
  try { items.value = await request(); return true }
  catch (e) { ElMessage.error(errorText(e)) }
  finally { busy.value = false }
}
const load = () => run(categoryApi.adminList)
const update = (item,data) => run(() => categoryApi.update(item.id,data))
async function toggle(item) {
  if (item.enabled && !await ElMessageBox.confirm(`停用「${item.name}」后，未提交的单据需改选类型。`,'确认停用').catch(() => false)) return
  await update(item,{enabled:!item.enabled})
}
async function create() {
  if (name.value.trim() && await run(() => categoryApi.create({direction:direction.value,name:name.value.trim()}))) name.value=''
}
onMounted(load)
</script>
<style scoped>
.name { flex:1; min-width:120px; overflow-wrap:anywhere }
</style>
