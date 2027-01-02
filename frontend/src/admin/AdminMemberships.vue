<template>
  <div class="page registry-page">
    <PageHead title="房屋关系">
      <el-button text :aria-expanded="rules" @click="rules = !rules"><UiIcon name="doc" />身份与接任规则</el-button>
    </PageHead>
    <div v-if="rules" class="card rules">
      每条记录对应一位用户在一个专有部分的有效身份。户主也是产权业主，统计时单独计入户主。
      撤销户主认证后，其他产权业主中最早通过核验的用户将接任平台户主。无人符合条件时，户主暂时空缺。
    </div>
    <div ref="panel" class="card registry-panel">
      <div class="overview">
        <div class="quality" role="group" aria-label="身份筛选">
          <button v-for="[key, label] in tabs" :key="key" :aria-pressed="role === key" @click="role = key; filters.search()">
            {{ label }} <b>{{ counts[key] ?? '—' }}</b>
          </button>
        </div>
        <div class="modes" role="group" aria-label="房屋关系展示方式">
          <button :aria-pressed="!grouped && !detailed" @click="setMode('list')"><UiIcon name="menu" />简明</button>
          <button :aria-pressed="grouped" @click="setMode('unit')"><UiIcon name="home" />按房屋</button>
          <button v-if="!compact" :aria-pressed="detailed" @click="setMode('columns')"><UiIcon name="clipboard" />逐列核对</button>
        </div>
      </div>
      <MembershipFilters ref="filters" @search="search" @reset="role = 'all'; search({})" />
      <div v-if="hasIndirect" class="hint">结果包含同房成员，已标出通过业主姓名找到的关系。</div>
      <div v-if="failure" class="feedback" role="alert">
        {{ failure }}
        <el-button v-if="invalidPhone" @click="filters.search()">重新查询</el-button>
        <el-button v-else @click="load">重试</el-button>
      </div>
      <div v-else v-loading="loading" :aria-busy="loading" class="registry-scroll membership-scroll">
        <div v-if="!items.length" class="feedback" role="status">
          <template v-if="!loading">
            {{ filtered ? '没有符合条件的房屋关系' : '暂无有效房屋关系' }}
            <el-button v-if="filtered" link type="primary" @click="filters.reset()">清空筛选</el-button>
          </template>
        </div>
        <template v-else-if="grouped">
          <article v-for="group in items" :key="group.unit_id" class="house">
            <button class="house-title" @click="drawer.show(group.members[0], 'unit')">
              <span class="symbol"><UiIcon name="home" /></span>
              <span><strong>{{ group.members[0].specific_part }}</strong><small>{{ unitInfo(group.members[0]) }}</small></span>
              <span class="house-total">{{ group.total > group.members.length ? '匹配 ' + group.members.length + ' / ' + group.total + ' 人' : '共 ' + group.total + ' 人' }}</span>
              <span class="link">查看全户 ›</span>
            </button>
            <div class="members">
              <button v-for="row in group.members" :key="row.id" class="member" @click="drawer.show(row)">
                <span><strong>{{ personName(row) }}</strong><small class="phone">{{ row.user.phone || '未绑定手机号' }}</small>
                  <small v-if="row.same_unit_match" class="match">同房匹配</small></span>
                <MembershipRole :role="row.role" />
              </button>
            </div>
          </article>
        </template>
        <template v-else-if="compact">
          <article v-for="row in items" :key="row.id" class="relation">
            <div class="between">
              <button class="person" @click="drawer.show(row, 'user')">
                <span class="avatar">{{ initial(row) }}</span>
                <span><strong>{{ personName(row) }}</strong><small>{{ subtitle(row) }} · #{{ row.user.id }}</small></span>
              </button>
              <MembershipRole :role="row.role" />
            </div>
            <span class="phone">{{ row.user.phone || '未绑定手机号' }}</span>
            <small v-if="row.same_unit_match" class="match">同房匹配</small>
            <button class="part" @click="drawer.show(row, 'unit')">
              <strong>{{ row.specific_part }}</strong> <small>{{ unitInfo(row) }}</small>
            </button>
            <div class="between">
              <small>{{ formatDateTime(row.certified_at) }} · {{ sourceLabel(row) }}</small>
              <div class="actions"><button class="edit" @click="drawer.show(row)">关系详情</button></div>
            </div>
          </article>
        </template>
        <el-table v-else :key="detailed" :data="items" size="small" class="membership-table" :class="{ detailed }">
          <el-table-column :label="detailed ? '用户' : '用户 / 实名'" min-width="166">
            <template #default="{ row }">
              <div class="person">
                <span v-if="!detailed" class="avatar">{{ initial(row) }}</span>
                <div>
                  <button class="person-name" @click="drawer.show(row, 'user')">{{ detailed ? row.user.nickname || row.user.account_no : personName(row) }}</button>
                  <small>{{ detailed ? '' : subtitle(row) + ' · ' }}<router-link :to="'/users/' + row.user.id + '/profile'" target="_blank" rel="noopener" title="查看用户资料">#{{ row.user.id }}</router-link></small>
                  <small v-if="row.same_unit_match" class="match">同房匹配</small>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column v-if="detailed" label="实名" min-width="110">
            <template #default="{ row }">{{ row.real_name || '—' }}</template>
          </el-table-column>
          <el-table-column label="手机号" min-width="128">
            <template #default="{ row }"><span class="phone">{{ row.user.phone || '—' }}</span></template>
          </el-table-column>
          <el-table-column label="专有部分" min-width="160">
            <template #default="{ row }">
              <button class="part" @click="drawer.show(row, 'unit')"><strong>{{ row.specific_part }}</strong></button>
              <small v-if="!detailed">{{ unitInfo(row) }}</small>
            </template>
          </el-table-column>
          <template v-if="detailed">
            <el-table-column prop="building" label="楼栋" min-width="95" />
            <el-table-column label="单元" min-width="95"><template #default="{ row }">{{ row.unit_no || '—' }}</template></el-table-column>
            <el-table-column label="楼层" min-width="95"><template #default="{ row }">{{ row.floor || '—' }}</template></el-table-column>
            <el-table-column prop="room" label="房号" min-width="95" />
            <el-table-column prop="unit_type" label="类型" min-width="120" />
            <el-table-column label="面积 (㎡)" min-width="120"><template #default="{ row }">{{ row.area || '未登记' }}</template></el-table-column>
          </template>
          <el-table-column label="身份" min-width="101">
            <template #default="{ row }"><MembershipRole :role="row.role" /></template>
          </el-table-column>
          <el-table-column label="认证时间" min-width="150">
            <template #default="{ row }">{{ formatDateTime(row.certified_at) }}<small>{{ sourceLabel(row) }}</small></template>
          </el-table-column>
          <el-table-column label="操作" min-width="115" align="right">
            <template #default="{ row }">
              <div class="actions"><button class="edit" @click="drawer.show(row)">关系详情</button></div>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <div v-if="!failure" class="summary">
        <span v-if="totals" class="muted">{{ totals.relations }} 条有效关系 · {{ totals.users }} 位用户 · {{ totals.units }} 个专有部分</span>
        <PagerBar :total="total" :unit="grouped ? '个专有部分' : '条'" :page="page" :page-size="pageSize" sizable
                  @change="go" @update:page-size="size => { pageSize = size; go(1) }" />
      </div>
    </div>
    <MembershipDrawer ref="drawer" @changed="load" />
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { admin } from '@/shared/api'
import { ROLE_LABELS } from '@/shared/labels'
import { errorText, formatDateTime } from '@/shared/format'
import PageHead from '@/shared/PageHead.vue'
import PagerBar from '@/shared/PagerBar.vue'
import UiIcon from '@/portal/UiIcon.vue'
import MembershipDrawer from './MembershipDrawer.vue'
import MembershipFilters from './MembershipFilters.vue'
import MembershipRole from './MembershipRole.vue'
import { personName, preferredMode, rememberMode, sourceLabel, unitInfo } from './memberships'

const tabs = [['all', '全部关系'], ...Object.entries(ROLE_LABELS)]
const initial = row => Array.from(personName(row))[0]
const subtitle = row => row.real_name ? row.user.nickname || '未设昵称' : row.user.nickname ? '昵称' : '未实名'
const filters = ref(null)
const drawer = ref(null)
const panel = ref(null)
const rules = ref(false)
const compact = ref(false)
const mode = ref(preferredMode())
const grouped = computed(() => mode.value === 'unit')
const detailed = computed(() => !compact.value && mode.value === 'columns')
const role = ref('all')
const query = ref({})
const invalidPhone = computed(() => query.value.phone && query.value.phone.length < 4)
const filtered = computed(() => role.value !== 'all' || Object.keys(query.value).length > 0)
const counts = ref({})
const totals = ref(null)
const page = ref(1)
const pageSize = ref(20)
const total = ref(0)
const items = ref([])
const loading = ref(false)
const failure = ref('')
const hasIndirect = computed(() => items.value.some(item => item.same_unit_match || item.members?.some(m => m.same_unit_match)))

function setMode(value) {
  const regroup = grouped.value !== (value === 'unit')
  mode.value = value
  rememberMode(value)
  if (regroup) {
    items.value = []
    go(1)
  }
}

function search(params) {
  query.value = params
  go(1)
}

function go(value) {
  page.value = value
  load()
}

let requestId = 0
async function load() {
  const id = ++requestId
  failure.value = ''
  loading.value = true
  try {
    if (invalidPhone.value) throw new Error('请输入手机号后四位或连续 5 至 11 位数字')
    const data = await admin.memberships({
      ...query.value, page: page.value, page_size: pageSize.value,
      ...(role.value === 'all' ? {} : { role: role.value }),
      ...(grouped.value ? { group_by: 'unit' } : {})
    })
    if (id !== requestId) return
    total.value = data.count
    counts.value = data.role_counts || { [role.value]: data.count }
    totals.value = data.totals
    const last = Math.max(1, Math.ceil(data.count / pageSize.value))
    if (page.value > last) return go(last)
    items.value = data.results
  } catch (e) {
    if (id !== requestId) return
    counts.value = {}
    items.value = []
    failure.value = errorText(e)
  } finally {
    if (id === requestId) loading.value = false
  }
}

let observer
onMounted(() => {
  load()
  if (typeof ResizeObserver === 'undefined') return
  observer = new ResizeObserver(([entry]) => { compact.value = entry.contentRect.width < 820 })
  observer.observe(panel.value)
})
onBeforeUnmount(() => observer?.disconnect())
</script>

<style scoped src="./registryList.css"></style>
<style scoped src="./memberships.css"></style>
