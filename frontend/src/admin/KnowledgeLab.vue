<template>
  <section class="kb-lab kb-stack">
    <header class="kb-line">
      <div class="kb-row"><h1>测试与分析</h1><small>知识库管理</small></div>
      <div class="kb-row">
        <el-button :disabled="busy" @click="reload">刷新数据</el-button>
        <el-button :disabled="busy" @click="emit('back')">返回资料管理</el-button>
      </div>
    </header>
    <nav class="kb-tabs" aria-label="测试与分析">
      <button v-for="(label,i) in tabs" :key="label" :aria-pressed="tab===i" :class="{current:tab===i}" @click="tab=i">
        <el-icon><component :is="[DataAnalysis,User,Share,FolderChecked,Search][i]"/></el-icon>{{ label }}
        <small v-if="i===4">{{ gaps.length }}</small>
      </button>
    </nav>
    <p v-if="error" role="alert">{{ error }}</p>
    <div v-if="notice" role="status" class="kb-hint">{{ notice }}</div>
    <p v-if="!data && !error">正在加载评测数据…</p>
    <template v-if="data">
      <template v-if="tab===0">
        <div class="lab-grid">
          <section class="kb-panel kb-pad kb-stack">
            <div class="kb-line"><h2>目标文档命中率</h2><el-tag>Top 5</el-tag></div>
            <div class="lab-ring" :style="{'--rate':rate(evaluated)||'0%'}">
              <div><strong>{{ rate(evaluated)||'—' }}</strong><small>{{ hits(evaluated) }} / {{ evaluated.length }} 题</small></div>
            </div>
            <div class="kb-line"><small>未命中 {{ evaluated.length-hits(evaluated) }} 题</small><small>未评测 {{ data.cases.length-evaluated.length }} 题</small></div>
          </section>
          <section class="kb-panel kb-pad kb-stack">
            <div class="kb-line"><h2>各专家命中情况</h2><small>最近一次有效评测</small></div>
            <div v-for="(name,k) in experts" :key="k" class="kb-stack lab-bar">
              <div class="kb-line">
                <div><b>{{ name }}</b> <small>{{ kindLabels[k] }} · {{ data.counts[k] }} 份可检索</small></div>
                <div class="kb-row"><small>{{ hits(sample(k)) }} / {{ sample(k).length }}</small>
                  <strong>{{ rate(sample(k))||'—' }}</strong>
                  <button class="kb-link" @click="filter=k;page=1">逐题查看</button>
                </div>
              </div>
              <div class="lab-meter"><span :style="{width:rate(sample(k))||'0%'}"></span></div>
            </div>
          </section>
        </div>
        <small>前五条结果中包含指定文档即为命中。每题只计最近一次成功执行的结果，未测题、缺原件及自由测试不计入。资料变动后请重新评测。</small>
        <section class="kb-panel kb-pad kb-stack">
          <div class="kb-line"><h2>评测题库 · {{ data.cases.length }} 题</h2>
            <div class="kb-row">
              <select v-model="filter" aria-label="评测专家" @change="page=1">
                <option value="">全部专家</option><option v-for="(name,k) in experts" :key="k" :value="k">{{name}}</option>
              </select>
              <el-button :disabled="busy" @click="edit()">新增评测题</el-button>
              <el-button type="primary" :disabled="busy||!testable.length" @click="batch(testable)">评测 {{ testable.length }} 题</el-button>
            </div>
          </div>
          <div v-if="!filtered.length" class="kb-hint">暂无评测题。添加问题、指定专家和预期命中的文档后即可开始评测。</div>
          <article class="lab-case" v-for="row in filtered.slice((page-1)*6,page*6)" :key="row.id">
            <div class="kb-line"><b>{{ row.query }}</b><el-tag :type="row.result.rank?'success':row.checked_at?'warning':'info'">{{ resultText(row) }}</el-tag></div>
            <small>{{ experts[row.kind] }} · 目标 {{ row.title }} {{ row.target?'#'+row.target:'（待补录）' }}</small>
            <small v-if="row.stale">目标资料已变化，当前显示历史结果，请复测。</small>
            <details v-if="row.checked_at">
              <summary>命中详情 · {{ new Date(row.checked_at).toLocaleString() }} · {{ row.result.elapsed_ms }} ms</summary>
              <div v-for="(h,i) in row.result.hits" :key="i">{{ i+1 }}. {{ h.title }} #{{ h.id }} · 修订 {{ h.revision }} · {{ h.locator }}</div>
              <p v-if="!row.result.hits.length">没有返回资料</p>
              <small v-if="row.previous!=null">上次 {{ row.previous?'第 '+row.previous+' 位命中':'未命中' }}</small>
            </details>
            <div class="kb-row">
              <button class="kb-link" @click="tryRow(row)">独立测试</button>
              <button v-if="row.target" class="kb-link" :disabled="busy" @click="batch([row])">检索复测</button>
              <button v-if="isGap(row)" class="kb-link" @click="showGap(row)">分析缺口</button>
              <button class="kb-link" :disabled="busy" @click="edit(row)">编辑</button>
              <button class="kb-link" :disabled="busy" @click="archive(row)">移出题库</button>
            </div>
          </article>
          <el-pagination v-if="filtered.length>6" v-model:current-page="page" :total="filtered.length" :page-size="6" layout="prev, pager, next" :pager-count="5"/>
        </section>
      </template>
      <KnowledgeRuns v-show="tab===1||tab===2" ref="runs" :history="data.history" :configured="data.configured"
        :counts="data.counts" :full="tab===2" :active="tab===1||tab===2" @flow="tab=2" @reload="load" @add="fromRun"/>
      <div class="lab-grid" v-if="tab===3">
        <section class="kb-panel kb-pad kb-stack">
          <div class="kb-line"><h2>自动推荐分类</h2><small>{{ data.suggestions.filter(r=>!r.ignored).length }} 项待确认</small></div>
          <p v-if="!data.suggestions.length">暂无新的跨库关联建议。</p>
          <div v-for="r in data.suggestions.slice(0,limit)" :key="keyOf(r)">
            <button class="lab-item" :class="{selected:r===suggestion}" @click="choose(r)">
              <b>{{ r.title }}</b><small>#{{ r.target }} → {{ kindLabels[r.kind] }} · {{ r.ignored?'已忽略':'待确认' }}</small>
            </button>
          </div>
          <button v-if="data.suggestions.length>limit" class="kb-link" @click="limit+=10">显示更多</button>
        </section>
        <section class="kb-panel kb-pad kb-stack" v-if="suggestion && doc">
          <h2>{{ suggestion.title }} <small>#{{ doc.id }}</small></h2>
          <b>推荐增加「{{ kindLabels[suggestion.kind] }}」</b>
          <div class="kb-hint">
            <p v-if="suggestion.title_terms.length">标题包含 {{ suggestion.title_terms.join('、') }}</p>
            <p v-if="suggestion.body_terms.length">首个切片包含 {{ suggestion.body_terms.join('、') }}</p>
            <p v-if="suggestion.missed">{{ experts[suggestion.kind] }} 有 {{ suggestion.missed }} 道题未命中这份资料。</p>
          </div>
          <div v-for="(_,k) in doc.locations" :key="k">✓ {{ kindLabels[k] }} · {{ k }}　<small>保留原关联和目录</small></div>
          <label class="kb-row"><input type="checkbox" v-model="accept">{{ kindLabels[suggestion.kind] }} · {{ suggestion.kind }}　根目录</label>
          <small>仅增加访问范围，共用原件与索引。请先核对适用范围、隐私和版本。</small>
          <div class="kb-line">
            <button class="kb-link" @click="emit('govern',doc.id)">查看文档治理</button>
            <div class="kb-row">
              <el-button :disabled="busy" @click="decide(suggestion,suggestion.ignored?'restore':'ignore')">{{ suggestion.ignored?'恢复推荐':'忽略推荐' }}</el-button>
              <el-button type="primary" :disabled="busy||!accept||suggestion.ignored" @click="adopt">采纳推荐</el-button>
            </div>
          </div>
        </section>
      </div>
      <div v-if="tab===4" class="lab-grid">
        <section class="kb-panel kb-pad kb-stack">
          <div class="kb-line"><h2>知识缺口</h2><small>{{ gaps.length }} 组待处理</small></div>
          <p v-if="!gaps.length">暂无缺口。未评测的题目请先运行评测。</p>
          <button v-for="item in gaps" :key="keyOf(item)" class="lab-item" :class="{selected:item===gap}" @click="gapKey=keyOf(item)">
            <b>{{ item.title }} · {{ item.rows.length }} 题</b><small>{{ experts[item.kind] }} · {{ item.task?'已建任务':item.reason }}</small>
          </button>
        </section>
        <section v-if="gap" class="kb-panel kb-pad kb-stack">
          <div class="kb-line"><h2>{{ gap.title }}</h2><el-tag type="warning">{{ gap.reason }}</el-tag></div>
          <p class="kb-hint">{{ advice }}</p>
          <div v-for="r in gap.rows" :key="r.id" class="kb-line lab-case">
            <span>{{ r.query }}</span><button class="kb-link" @click="tryRow(r)">独立测试</button>
            <button class="kb-link" @click="edit(r)">修改目标</button>
          </div>
          <div v-if="gap.task" class="kb-hint">待补录 · {{ kindLabels[gap.kind] }} / {{gap.title}}。补齐资料后指定目标并复测。</div>
          <div class="kb-row">
            <el-button :disabled="busy||gap.task" @click="decide(gap,'task')">创建补录任务</el-button>
            <el-button v-if="byId(gap.target)" @click="emit('govern',gap.target)">文档治理</el-button>
            <el-button v-if="recommendation" type="primary" @click="choose(recommendation)">查看分类推荐</el-button>
            <el-button v-else-if="gap.target" type="primary" :disabled="busy" @click="batch(gap.rows)">复测 {{ gap.rows.length }} 题</el-button>
          </div>
        </section>
      </div>
    </template>
    <el-dialog v-model="editing" title="评测题设置" width="min(520px,95vw)" :close-on-click-modal="false">
      <form class="kb-ui kb-stack" @submit.prevent="saveCase">
        <label>测试问题<textarea v-model.trim="draft.query" maxlength="500" rows="3" required></textarea></label>
        <label>测试专家<select v-model="draft.kind"><option v-for="(name,k) in experts" :value="k" :key="k">{{name}}</option></select></label>
        <label>目标文档<select v-model="draft.target" required><option value="" disabled>选择文档</option><option :value="0">原件尚未收录</option>
          <option v-for="d in data?.docs" :value="d.id" :key="d.id">#{{d.id}} {{d.title}}</option></select></label>
        <label v-if="draft.target===0">待补录资料名称<input v-model.trim="draft.title" required maxlength="200"></label>
        <small>评测题全体管理员可见，请勿填写隐私信息。修改题目后需要重新评测。</small>
        <p v-if="error" role="alert">{{error}}</p>
        <el-button type="primary" native-type="submit" :loading="busy" :disabled="!draft.query||draft.target===''">保存评测题</el-button>
      </form>
    </el-dialog>
  </section>
</template>
<script setup>
import {computed,ref,onMounted,onBeforeUnmount,nextTick} from 'vue'
import {DataAnalysis,User,Share,FolderChecked,Search} from '@element-plus/icons-vue'
import {ElMessageBox} from 'element-plus'
import {cyberApi} from '@/shared/api'
import {experts} from './kbWorkspace'
import {kindLabels} from './cyberAdmin'
import KnowledgeRuns from './KnowledgeRuns.vue'

const emit=defineEmits(['back','govern'])
const tabs=['知识命中率','专家独立测试','完整编排测试','分类推荐','知识缺口']
const tab=ref(0),data=ref(null),error=ref(''),notice=ref(''),busy=ref(false),runs=ref()
const editing=ref(false),draft=ref({}),page=ref(1),filter=ref(''),limit=ref(10)
const selected=ref(''),gapKey=ref(''),accept=ref(false)
const keyOf=r=>r.kind+':'+(r.target||-r.id)
const byId=id=>data.value.docs.find(d=>d.id===id)
const hits=rows=>rows.filter(r=>r.result.rank>0).length
const rate=rows=>rows.length?+(100*hits(rows)/rows.length).toFixed(1)+'%':''
const sample=k=>evaluated.value.filter(r=>r.kind===k)
const resultText=r=>!r.checked_at?'未评测':r.result.rank?'第 '+r.result.rank+' 位命中':'未命中'
const evaluated=computed(()=>data.value.cases.filter(r=>r.checked_at))
const filtered=computed(()=>data.value.cases.filter(r=>!filter.value||r.kind===filter.value))
const testable=computed(()=>filtered.value.filter(r=>r.target))
const isGap=r=>!r.target||(r.checked_at&&!r.result.rank)
const gaps=computed(()=>{
  const groups=new Map()
  for(const r of (data.value?.cases||[]).filter(isGap)){
    const key=keyOf(r)
    if(!groups.has(key))groups.set(key,{...r,rows:[]})
    groups.get(key).rows.push(r)
  }
  return [...groups.values()].sort((a,b)=>b.rows.length-a.rows.length)
})
const gap=computed(()=>gaps.value.find(r=>keyOf(r)===gapKey.value)||gaps.value[0])
const suggestion=computed(()=>data.value.suggestions.find(r=>keyOf(r)===selected.value)||data.value.suggestions[0])
const doc=computed(()=>byId(suggestion.value?.target))
const recommendation=computed(()=>data.value.suggestions.find(r=>keyOf(r)===keyOf(gap.value)))
const advice=computed(()=>{
  const r=gap.value
  if(!byId(r.target))return '请先在资料管理中上传或恢复文档，再为问题指定目标。'
  if(recommendation.value)return '已有原件，但目标专家无法检索。核对内容和有效期后，可通过分类推荐增加关联。'
  return '上次检索未命中。请检查文档状态、可见范围和切片覆盖情况，处理后复测。'
})
let sequence=0,closed=false
onBeforeUnmount(()=>{closed=true;sequence++})
async function load(){
  const ticket=++sequence
  try{
    const value=await cyberApi.lab()
    if(ticket!==sequence)return
    data.value=value
    page.value=Math.min(page.value,Math.max(1,Math.ceil(filtered.value.length/6)))
  }catch(e){if(ticket===sequence)error.value=e.message}
}
function reload(){error.value='';notice.value='';accept.value=false;return load()}
onMounted(reload)
function choose(r){
  selected.value=keyOf(r)
  limit.value=Math.max(limit.value,data.value.suggestions.indexOf(r)+1)
  accept.value=false;tab.value=3
}
function showGap(r){gapKey.value=keyOf(r);tab.value=4}
async function tryRow(r){tab.value=1;await nextTick();runs.value.fill(r)}
function edit(r){
  error.value=''
  draft.value=r?{query:r.query,kind:r.kind,title:r.title,target:byId(r.target)?r.target:0,id:r.id,version:r.version}
    :{kind:filter.value||'GENERAL',title:'',target:'',query:''}
  editing.value=true
}
function fromRun(r){edit();draft.value.query=r.query;draft.value.kind=r.kind||'GENERAL'}
async function perform(fn){
  if(busy.value)return
  busy.value=true;notice.value='';error.value=''
  try{await fn()}catch(e){error.value=e.message}
  finally{await load();busy.value=false}
}
async function confirm(text){
  try{await ElMessageBox.confirm(text,'确认操作',{confirmButtonText:'确认',cancelButtonText:'取消',type:'warning'});return true}
  catch{return false}
}
function saveCase(){
  const d=draft.value
  return perform(async()=>{
    await cyberApi.labAction({...d,action:d.id?'edit':'add',target:d.target||null})
    editing.value=false;filter.value=d.kind;tab.value=d.target?0:4
    notice.value='评测题已保存。'
  })
}
async function archive(r){
  if(await confirm('移出此题将同时从统计中排除其评测结果。')){
    await perform(()=>cyberApi.labAction({action:'archive',id:r.id,version:r.version}))
  }
}
function decide(r,action){
  accept.value=false
  return perform(()=>cyberApi.labAction({action,target:r.target,kind:r.kind,id:r.id,version:r.version}))
}
async function adopt(){
  const r=suggestion.value,d=doc.value
  if(!accept.value||!await confirm('将「'+r.title+'」关联到'+kindLabels[r.kind]+'，'+experts[r.kind]+'将获得检索权限。保留原库位置。'))return
  await perform(async()=>{
    await cyberApi.govern(d.id,{action:'links',locations:{...d.locations,[r.kind]:null},expected_version:d.version})
    accept.value=false
    notice.value='已关联「'+r.title+'」。'+(r.missed?'复测后更新命中率。':'')
    if(r.missed)showGap(r)
  })
}
async function batch(rows){
  if(!await confirm('将依次检索 '+rows.length+' 道题，可能产生向量费用。每题保留最近一次有效结果。'))return
  await perform(async()=>{
    const failed=[]
    let count=0,index=0
    for(const row of rows){
      if(closed)break
      notice.value='正在评测 '+(++index)+' / '+rows.length
      try{
        const result=await cyberApi.labAction({action:'benchmark',id:row.id,version:row.version})
        if(result.rank)count++
      }catch(e){failed.push('#'+row.id+' '+e.message)}
    }
    notice.value='本次命中 '+count+' / '+(index-failed.length)+' 题，原命中 '+hits(rows)+' / '+rows.length+' 题。'
    if(failed.length)error.value='执行失败 '+failed.length+' 题，保留原结果。'+failed.slice(0,3).join('；')
  })
}
</script>
<style src="./knowledgeLab.css"></style>
