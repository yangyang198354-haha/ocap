<template>
  <section class="kb-stack kb-govern">
    <header class="kb-line">
      <div class="kb-row"><h1>知识库管理</h1><el-tag>文档治理</el-tag></div>
      <el-button :icon="ArrowLeft" :disabled="busy" @click="emit('back')">返回资料管理</el-button>
    </header>
    <div class="kb-line">
      <div class="kb-row">
        <el-icon class="kb-doc-symbol"><Document/></el-icon>
        <div>
          <div class="kb-row">
            <select aria-label="选择治理文档" :value="doc.id" :disabled="busy" @change="selectDoc">
              <option v-for="d in available" :key="d.id" :value="d.id">{{ d.title }} · #{{ d.id }}</option>
            </select>
            <el-tag v-if="doc.edition">{{ doc.edition }}</el-tag>
          </div>
          <small>{{ doc.format }}　·　修订 {{ doc.revision }}　·　{{ doc.chunk_count??0 }} 个切片　·　{{ libraries.length }} 个关联库</small>
        </div>
      </div>
      <div class="kb-row">
        <b :class="{'kb-link':ready(doc)}">{{ status(doc) }}</b>
        <el-button v-if="doc.state==='QUEUED'" :disabled="busy" @click="reload">刷新状态</el-button>
        <el-button :icon="Edit" @click="period=true">有效期</el-button>
        <el-button @click="logs=true;fetchLogs()">操作记录</el-button>
      </div>
    </div>
    <nav class="kb-tabs" aria-label="文档治理">
      <button v-for="(name,i) in tabs" :key="name" :class="{current:i===tab}" :aria-pressed="i===tab"
        :disabled="busy" @click="tab=i;query='';message=''">
        <el-icon><component :is="[Connection,Collection,Clock,List,Search][i]"/></el-icon>{{ name }}
      </button>
    </nav>
    <p v-if="error" role="alert">{{ error }} <button class="kb-link" @click="reload()">重新加载</button></p>
    <p v-if="message" role="status" class="kb-hint">{{ message }}</p>
    <section v-if="tab===0" class="kb-panel kb-pad kb-stack">
      <div class="kb-line"><h2>关联知识库</h2><el-tag>已选 {{ selected.length }} / 3</el-tag></div>
      <div class="kb-hub"><el-icon><Files/></el-icon> 一份原件 · 共享 {{ doc.chunk_count??0 }} 个切片</div>
      <div class="kb-libraries kb-targets">
        <section v-for="(name,k) in kindLabels" :key="k" class="kb-record" :class="[k,{matched:enabled[k]}]">
          <label class="kb-line"><b>{{ name }}</b><input type="checkbox" :aria-label="'关联'+name" v-model="enabled[k]" :disabled="busy||blocked(k)"></label>
          <KnowledgeArt :kind="k"/>
          <div><strong>{{ experts[k] }}</strong><small>{{ k }}</small></div>
          <select v-if="enabled[k]" v-model="dirs[k]" :disabled="busy" :aria-label="name+'目录'">
            <option :value="null">根目录</option>
            <option v-for="f in options(k)" :key="f.id" :value="f.id">{{ f.label }}</option>
          </select>
          <el-button v-else :disabled="busy||blocked(k)" :icon="Plus" @click="enabled[k]=true">添加关联</el-button>
          <small>{{ blocked(k)?'仅支持 PDF、DOCX':linkedState(k) }}</small>
        </section>
      </div>
      <div class="kb-line">
        <small>{{ selected.length?'保存后关联 '+selected.map(k=>kindLabels[k]).join('、')+'，内容更新将同步到各关联库。':'至少保留一个知识库。' }}</small>
        <div class="kb-row">
          <el-button v-if="dirty" :disabled="busy" @click="resetLinks">撤销修改</el-button>
          <el-button type="primary" :loading="busy" :disabled="!dirty||!selected.length" @click="saveLinks">保存关联</el-button>
        </div>
      </div>
      <div class="kb-line">
        <small>{{ ready(doc)?'当前可用专家　'+libraries.map(k=>experts[k]).join('、'):'当前文档不参与检索' }}</small>
        <button class="kb-link" @click="tab=4">验证检索范围 →</button>
      </div>
    </section>
    <KnowledgeSlices v-else-if="tab===1" :doc="doc" :busy="busy" @publish="publish" @test="test"/>
    <KnowledgeCompare v-else-if="tab===2" :doc="doc" :busy="busy" @rollback="rollback"/>
    <KnowledgeHealth v-else-if="tab===3" :doc="doc" :path="path" :busy="busy" @review="review" @jump="tab=$event"
      @period="period=true" @toggle="toggle" @select="emit('select',$event)"/>
    <KnowledgeTest v-else fixed :key="doc.version" :doc="doc" :stats="stats" :initial-query="query" @browse="emit('browse',$event)" @locate="(...args)=>emit('locate',...args)"/>
    <el-dialog v-model="period" title="有效期管理" width="min(480px,94vw)" @open="start=doc.valid_from||'';end=doc.valid_until||''">
      <div class="kb-ui kb-stack">
        <div class="kb-pair"><label>生效日期<input type="date" v-model="start"></label><label>截止日期（含当天）<input type="date" v-model="end"></label></div>
        <small>留空表示不限。按北京时间计算，有效期外所有关联库均停止检索。</small>
        <p v-if="invalid" role="alert">截止日期不能早于生效日期</p>
        <p v-if="error" role="alert">{{ error }}</p>
        <div class="kb-row"><el-button @click="period=false">取消</el-button>
          <el-button type="primary" :disabled="invalid" :loading="busy" @click="savePeriod">保存日期</el-button></div>
      </div>
    </el-dialog>
    <el-drawer v-model="logs" title="操作记录 · 最近 100 条" size="min(460px,95vw)">
      <div class="kb-ui kb-stack">
        <p v-if="!records.length">暂无记录</p>
        <article v-for="(r,i) in records" :key="i" class="kb-record">
          <b>{{ actionLabels[r.action.replace('CYBER_DOCUMENT_','')] || r.action }}</b>
          <small>{{ new Date(r.occurred_at).toLocaleString() }} · {{ r.actor_label }} · {{ r.result }}</small>
        </article>
      </div>
    </el-drawer>
  </section>
</template>

<script setup>
import {computed,ref,reactive} from 'vue'
import {ElMessageBox} from 'element-plus'
import {ArrowLeft,Document,Edit,Connection,Collection,Clock,List,Search,Files,Plus} from '@element-plus/icons-vue'
import {cyberApi} from '@/shared/api'
import {kindLabels} from './cyberAdmin'
import {experts,ready,status} from './kbWorkspace'
import KnowledgeArt from './KnowledgeArt.vue'
import KnowledgeTest from './KnowledgeTest.vue'
import KnowledgeSlices from './KnowledgeSlices.vue'
import KnowledgeCompare from './KnowledgeCompare.vue'
import KnowledgeHealth from './KnowledgeHealth.vue'

const props=defineProps({initial:Object,options:Function,stats:Object,path:Function,choices:Array})
const emit=defineEmits(['back','changed','select','locate','browse'])
const tabs=['多库关联','智能切片','版本对比','质量巡检','检索测试']
const actionLabels={LINKS:'更新关联库',SLICING:'发布切片',REVIEWED:'重复文件复核',ROLLBACK:'版本回退',
  UPDATED:'更新资料',UPLOADED:'上传资料',RETRY:'重新解析',CANCEL:'取消处理',COPY:'复制资料',MOVED:'移动资料',
  RENAMED:'重命名',TRASH:'移入回收站',RESTORE:'恢复资料',PAUSE:'暂停检索',RESUME:'恢复检索'}
const doc=ref(props.initial),tab=ref(0),query=ref(''),message=ref(''),error=ref(''),busy=ref(false)
const enabled=reactive({}),dirs=reactive({}),logs=ref(false),records=ref([])
const period=ref(false),start=ref(''),end=ref('')
const invalid=computed(()=>Boolean(start.value&&end.value&&end.value<start.value))
const locations=computed(()=>doc.value.locations||{[doc.value.kind]:doc.value.folder_id})
const libraries=computed(()=>Object.keys(locations.value))
const selected=computed(()=>Object.keys(kindLabels).filter(k=>enabled[k]))
const available=computed(()=>[doc.value,...props.choices.filter(d=>d.id!==doc.value.id)])
const dirty=computed(()=>Object.keys(kindLabels).some(k=>enabled[k]!==libraries.value.includes(k)||(enabled[k]&&dirs[k]!==locations.value[k])))
const blocked=k=>k==='CASE'&&!['PDF','DOCX'].includes(doc.value.format)
function selectDoc(e){emit('select',available.value.find(d=>d.id===Number(e.target.value)))}
function linkedState(k){
  if(enabled[k]!==libraries.value.includes(k))return enabled[k]?'待添加':'待解除'
  if(!enabled[k])return '未关联'
  return dirs[k]!==locations.value[k]?'待调整目录':status(doc.value)
}
function resetLinks(){
  for(const k of Object.keys(kindLabels)){
    enabled[k]=libraries.value.includes(k)
    dirs[k]=locations.value[k]??null
  }
}
resetLinks()
async function reload(){
  try{doc.value=await cyberApi.document(doc.value.id);resetLinks();error.value=''}
  catch(e){error.value=e.message}
}
async function fetchLogs(){
  records.value=[]
  try{records.value=(await cyberApi.sections(doc.value.id,{logs:1})).results}
  catch(e){error.value=e.message}
}
async function save(run,notice,warning){
  if(busy.value)return
  if(warning)try{await ElMessageBox.confirm(warning,'确认操作',{confirmButtonText:'确认',cancelButtonText:'取消',type:'warning'})}catch{return}
  busy.value=true;error.value='';message.value=''
  try{
    await run(doc.value.id,doc.value.version)
    period.value=false
    await reload()
    emit('changed')
    message.value=notice
  }catch(e){error.value=e.message}
  finally{busy.value=false}
}
function saveLinks(){
  const next=Object.fromEntries(selected.value.map(k=>[k,dirs[k]]))
  save((id,expected_version)=>cyberApi.govern(id,{action:'links',locations:next,expected_version}),
    '已保存关联，共用原件和索引。','关联范围从 '+libraries.value.map(k=>kindLabels[k]).join('、')+' 改为 '+selected.value.map(k=>kindLabels[k]).join('、')+'。解除关联将停止对应专家检索。')
}
function savePeriod(){
  save((id,expected_version)=>cyberApi.update(id,{expected_version,expected_revision:doc.value.revision,valid_from:start.value,valid_until:end.value}),'有效期已更新。')
}
function publish(config){
  save((id,expected_version)=>cyberApi.govern(id,{action:'slicing',expected_version,...config}),
    '已提交切片任务，可在处理任务中查看。','所有关联库将同步重建索引，期间暂时退出检索，可能产生向量费用。')
}
function rollback(revision){
  save((id,expected_version)=>cyberApi.rollback(id,{revision,expected_version}),
    '已创建新修订，正在重新解析。','恢复修订 '+revision+' 的原件与业务版本，保留当前目录、关联及有效期。手动切片规则将清空，重新解析可能产生费用。')
}
function toggle(){
  const action=doc.value.active?'pause':'resume'
  save((id,version)=>cyberApi.bulk({action,items:[{id,version}]}),'检索设置已更新。','此操作影响所有关联库，有效期设置保留。')
}
function review(checksum){
  save((id,expected_version)=>cyberApi.govern(id,{action:'reviewed',expected_version,checksum}),
    '已标记复核，保留所有原件。','确认保留这些同内容原件并标记当前文档已复核？')
}
function test(text){query.value=text;tab.value=4}
</script>
<style src="./kbGovernance.css"></style>
