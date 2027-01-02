<template>
  <div ref="workspace" class="page kb-ui kb-work">
    <KnowledgeLab v-if="lab" @back="lab=false;loadAll()" @govern="openManaged"/>
    <KnowledgeGovernance v-else-if="managed" :key="managed.id" :initial="managed" :options="options" :stats="stats"
      :path="path" :choices="documents" @back="managed=null;loadAll()" @select="managed=$event"
      @changed="loadAll()" @locate="locate" @browse="managed=null;enter($event)" />
    <template v-else>
    <header class="kb-line">
      <h1>知识库管理</h1>
      <div class="kb-row">
        <el-button @click="lab=true">测试与分析</el-button>
        <el-button :icon="Refresh" aria-label="刷新处理状态" :loading="loading" @click="loadAll()">刷新</el-button>
        <template v-if="tab===0">
          <el-button :icon="FolderAdd" @click="openCreateFolder()">新建文件夹</el-button>
          <el-button type="primary" :icon="Upload" @click="upload.open(scope,selectedFolder?.id)">上传资料</el-button>
        </template>
      </div>
    </header>
    <nav class="kb-tabs" aria-label="知识库功能">
      <button v-for="(label,i) in ['资料管理','检索测试','处理任务','回收站']" :key="label" :class="{current:tab===i}" :aria-pressed="tab===i" @click="switchTab(i)">
        <el-icon><component :is="[Files,Search,List,Delete][i]"/></el-icon>{{ label }}
        <span v-if="i===2&&overview?.failed" class="kb-alert">{{ overview.failed }} 失败</span>
        <small v-else-if="i===2&&overview?.pending">{{ overview.pending }}</small>
        <small v-if="i===3&&overview?.trash">{{ overview.trash }}</small>
      </button>
    </nav>
    <p v-if="message" class="kb-hint" role="status">{{ message }}</p>
    <p v-if="error" role="alert">{{ error }}</p>
    <section v-if="tab===0" class="kb-libraries" aria-label="知识库概况">
      <button v-for="(name,k) in kindLabels" :key="k" :class="['kb-panel',k,{current:scope===k}]" :aria-pressed="scope===k" @click="enter(k)">
        <b>{{ name }}</b> <strong>{{ overview?stats[k].total:'—' }}</strong>
        <small>{{ experts[k] }} <span v-if="overview&&!stats[k].ready" class="kb-alert">{{ stats[k].total?'暂无可检索':'空库' }}</span>
          <span v-else-if="overview">· {{ stats[k].ready }} 可检索</span>
        </small>
        <KnowledgeArt :kind="k"/>
      </button>
    </section>
    <KnowledgeTest v-if="tab===1" :scope="scope" :stats="stats" :doc="target" @browse="enter" @locate="locate"/>
    <section v-else class="kb-panel" :class="{'kb-desk':tab===0}">
      <aside v-if="tab===0" class="kb-stack kb-tree" :class="{opened:treeOpen}">
        <div class="kb-line"><h2>知识库目录</h2><button class="kb-link" @click="toggleTree">{{ expanded?'收起':'展开' }}全部</button></div>
        <input v-model="directoryQuery" type="search" placeholder="搜索目录" aria-label="搜索目录">
        <button class="kb-path" :class="{current:!scope&&folderSelection==='all'}" @click="enter('','all')"><el-icon><Grid/></el-icon>全部资料 <small>{{ total }}</small></button>
        <button class="kb-path" :class="{current:folderSelection==='root'}" @click="enter(scope,'root')">根目录（未分类）<small>{{ rootCount }}</small></button>
        <el-tree :key="treeKey" ref="treeRef" :data="treeData" :indent="12" highlight-current node-key="key"
          :default-expand-all="expanded||!!directoryQuery" :current-node-key="currentKey" :expand-on-click-node="false"
          :props="{ label:'name',children:'children' }" empty-text="没有匹配的目录" @node-click="nodeClick">
          <template #default="{data}">
            <div class="kb-node" :title="data.name">
              <el-icon><component :is="data.root?Collection:Folder"/></el-icon>
              <span>{{ data.name }}</span><small>{{ data.total }}</small>
            </div>
          </template>
        </el-tree>
        <div v-if="selectedFolder" class="kb-stack kb-folder-actions">
          <b>{{ selectedFolder.name }}</b>
          <small v-if="!overview?.scopes[selectedFolder.id]">原有共享目录，修改会影响使用该目录的所有库。</small>
          <button class="kb-link" @click="openRenameFolder(selectedFolder)">重命名文件夹</button>
          <button class="kb-link" @click="openMoveFolder(selectedFolder)">移动文件夹</button>
          <button class="kb-red" @click="removeFolder(selectedFolder)">删除文件夹</button>
        </div>
      </aside>
      <div class="kb-main">
        <div class="kb-pad kb-stack">
          <div v-if="!tab" class="kb-row">
            <button class="kb-link kb-mobile" @click="treeOpen=!treeOpen">{{ treeOpen?'隐藏目录':'浏览目录' }}</button>
            <button v-if="scope||selectedFolder" class="kb-link" aria-label="返回上一级" @click="up"><el-icon><ArrowLeft/></el-icon></button>
            <button class="kb-link" @click="enter(scope)">{{ kindLabels[scope]||'全部资料' }}</button>
            <template v-for="node in trail" :key="node.id"><small>/</small><button class="kb-link" @click="enter(scope,node.id)">{{ node.name }}</button></template>
            <b v-if="folderSelection==='root'">/ 根目录</b>
          </div>
          <div v-if="tab===2" class="kb-line"><h2>处理任务</h2><small>每份资料显示当前修订的最新任务 · 自动刷新</small></div>
          <div v-if="tab===3" class="kb-hint">回收站资料不参与检索。恢复时可选原位置或指定目录，彻底删除不可撤销。</div>
          <div v-if="!tab&&scope&&overview&&!stats[scope].ready" class="kb-hint">{{ experts[scope] }}暂无可检索的资料。请上传文件或恢复已暂停的资料。</div>
          <form v-if="tab!==2" class="kb-row cyber-doc-search" @submit.prevent="search">
            <input v-model="keyword" type="search" maxlength="200" aria-label="搜索标题" placeholder="搜索标题、正文或备注">
            <el-button native-type="submit" :icon="Search">搜索</el-button>
            <el-button v-if="appliedKeyword" @click="keyword='';search()">清除搜索</el-button>
            <button v-if="!tab&&scope&&appliedKeyword" type="button" class="kb-link" @click="searchAll">全部库搜索</button>
          </form>
          <div class="kb-row">
            <button v-if="state||ext||appliedKeyword||deep" class="kb-link" @click="clearFilters();load()">清除筛选</button>
            <select v-if="tab!==3" v-model="state" aria-label="处理状态" @change="resetList">
              <option value="">全部状态</option>
              <option v-for="k in tab===2?['QUEUED','RUNNING','COMPLETE','FAILED','CANCELLED']:['READY','PAUSED','FUTURE','EXPIRED','QUEUED','FAILED','CANCELLED']" :key="k" :value="k">{{ ({PAUSED:'已暂停',FUTURE:'未生效',EXPIRED:'已失效'})[k]||stateLabels[k] }}</option>
            </select>
            <template v-if="tab!==2">
              <select v-model="ext" aria-label="格式筛选" @change="resetList"><option value="">全部格式</option><option v-for="k in ['DOCX','PDF','PNG','JPG','JPEG','TXT']" :key="k">{{ k }}</option></select>
              <select v-if="!tab" v-model="order" aria-label="排序" @change="resetList"><option value="">默认顺序</option><option value="updated">最近更新</option><option value="title">名称顺序</option><option value="chunks">切片最多</option></select>
              <label class="kb-row" v-if="!tab&&(selectedFolder||scope&&folderSelection==='all')"><input v-model="deep" type="checkbox" @change="resetList">包含子目录</label>
              <small v-if="!tab"> {{ subdirs.length }} 个文件夹 · {{ count }} 份资料</small>
            </template>
          </div>
          <div v-if="chosen.length" class="kb-hint kb-row">
            已选 {{ chosen.length }} 项
            <template v-if="tab===3">
              <button class="kb-link" @click="action('restore',chosen)">恢复</button>
              <button class="kb-red" @click="action('purge',chosen)">彻底删除</button>
            </template>
            <template v-else>
              <button v-for="a in ['move','copy','pause','resume','trash']" :key="a" :class="a==='trash'?'kb-red':'kb-link'" @click="action(a,chosen)">{{ labels[a] }}</button>
            </template>
          </div>
        </div>
        <el-table :data="rows" v-loading="loading||documentBusy" :empty-text="emptyText" @selection-change="chosen=$event" aria-label="知识库资料列表">
          <el-table-column v-if="tab!==2" type="selection" width="40" :selectable="selectable"/>
          <el-table-column :label="tab===2?'任务名称':'名称'" :min-width="compact?138:208">
            <template #default="{row}">
              <button class="kb-name" @click="row.dir?enter(scope,row.id):tab===3?null:detail.open(row)" :disabled="tab===3">
                <el-icon v-if="row.dir" :size="26" color="var(--warning)"><FolderOpened/></el-icon>
                <span v-else class="kb-file" :class="row.format">{{ row.format||'文档' }}</span>
                <span>{{ row.title }}<small v-if="row.dir">{{ row.total }} 份资料</small>
                  <small v-else>{{ row.edition }} {{ Object.keys(row.locations||{[row.kind]:null}).map(k=>kindLabels[k]).join(' / ') }} · {{ experts[scope||row.kind] }}</small>
                  <small v-if="!row.dir&&(!scope||deep||tab||appliedKeyword)">{{ path(scope&&row.locations?row.locations[scope]:row.folder_id) }}</small>
                  <small v-if="compact&&!row.dir">{{ tab===2?'尝试 '+row.attempts+' 次':(row.chunk_count??'—')+' 个切片' }} · {{ day(tab===3?row.trashed_at:row.updated_at) }}</small>
                </span>
              </button>
              <button v-if="!row.dir&&!tab" class="kb-link" @click="managed=row">文档治理</button>
              <small v-if="row.error_code||row.job_error" class="kb-red">{{ row.error_code==='OCR_PARTIAL'?'部分文字未识别':row.error_code||row.job_error }}</small>
            </template>
          </el-table-column>
          <el-table-column label="状态" :width="compact?84:104"><template #default="{row}">
            <small v-if="row.dir">文件夹</small>
            <span v-else class="kb-status" :class="{ok:tab===2?row.job_state==='COMPLETE':ready(row),bad:row.state==='FAILED'}">{{ tab===2?(row.job_state==='COMPLETE'?'已完成':stateLabels[row.job_state]):status(row) }}</span>
          </template></el-table-column>
          <el-table-column v-if="!compact&&tab===2" prop="attempts" label="尝试" width="70"/>
          <el-table-column v-else-if="!compact" label="切片" width="66"><template #default="{row}">{{ row.chunk_count??'—' }}</template></el-table-column>
          <el-table-column v-if="!compact" :label="tab===3?'删除日期':'更新日期'" width="112"><template #default="{row}"><small>{{ day(tab===3?row.trashed_at:row.updated_at) }}</small></template></el-table-column>
          <el-table-column label="操作" :width="compact?64:72" fixed="right"><template #default="{row}">
            <el-dropdown trigger="click" :disabled="documentBusy" @command="command($event,row)">
              <button class="kb-more" :aria-label="'操作 '+row.title">•••</button>
              <template #dropdown><el-dropdown-menu>
                <el-dropdown-item v-for="key in actions(row)" :key="key" :command="key" :class="{'kb-red':['trash','purge','deleteFolder'].includes(key)}">{{ labels[key] }}</el-dropdown-item>
              </el-dropdown-menu></template>
            </el-dropdown>
          </template></el-table-column>
        </el-table>
        <PagerBar :total="count" :page="page" :page-size="pageSize" @change="go" @update:page-size="changePageSize"/>
      </div>
    </section>
    </template>
    <KnowledgeUpload ref="upload" :options="options" @saved="saved"/>
    <KnowledgeDetail ref="detail" :path="path" @edit="edit" @test="test"/>
    <el-dialog v-model="destination.visible" width="min(460px,95vw)" class="kb-modal" :title="labels[destination.action]">
      <div class="kb-ui kb-stack">
        <b>{{ destination.items.length }} 份资料</b>
        <label v-if="destination.action==='restore'" class="kb-row"><input v-model="destination.original" type="checkbox">恢复至各自原位置</label>
        <template v-if="!destination.original">
          <label>目标知识库<select v-model="destination.kind" aria-label="目标知识库" @change="destination.folder=''"><option v-for="(label,k) in kindLabels" :key="k" :value="k">{{ label }}</option></select></label>
          <label>目标位置<select v-model="destination.folder" aria-label="目标位置"><option value="">根目录</option><option v-for="f in options(destination.kind)" :key="f.id" :value="f.id">{{ f.label }}</option></select></label>
          <div class="kb-hint">目标专家 · {{ experts[destination.kind] }}。{{ destination.action==='copy'?'副本默认暂停检索，确认版本后再启用。':'跨库移动将改变专家可用的资料。' }}</div>
        </template>
        <p v-if="error" role="alert">{{ error }}</p>
        <el-button type="primary" :loading="documentBusy" @click="applyDestination">确认{{ labels[destination.action] }}</el-button>
      </div>
    </el-dialog>
    <el-dialog v-model="folderDialog.visible" :title="folderDialog.heading" width="440px" :close-on-click-modal="false" class="cyber-kb-dialog">
      <p role="alert" v-if="error">{{ error }}</p>
      <form class="knowledge-dialog-form" @submit.prevent="submitFolderDialog">
        <label v-if="folderDialog.mode !== 'move'">文件夹名称<input v-model="folderDialog.name" maxlength="200" :disabled="folderBusy" aria-label="文件夹名称" placeholder="请输入文件夹名称"></label>
        <label v-if="folderDialog.mode==='create'">所属知识库
          <select v-model="folderDialog.scope" aria-label="所属知识库" :disabled="folderBusy" @change="folderDialog.parentId=''">
            <option value="">共享目录</option>
            <option v-for="(name,k) in kindLabels" :key="k" :value="k">{{ name }}</option>
          </select>
        </label>
        <p v-else-if="folderDialog.folder && !overview?.scopes[folderDialog.folder.id]" class="cyber-muted">这是共享目录，修改会影响各库中的同一目录。</p>
        <label v-if="folderDialog.mode !== 'rename'">所属位置<select v-model="folderDialog.parentId" :disabled="folderBusy" aria-label="所属位置"><option value="">根目录</option><option v-for="item in folderDialogOptions" :key="item.id" :value="item.id">{{ item.label }}</option></select></label>
        <p v-if="folderDialog.mode === 'move'" class="cyber-muted">移动文件夹“{{ folderDialog.folder?.name }}”到新的位置。</p>
        <div class="cyber-actions"><el-button type="primary" native-type="submit" :loading="folderBusy" data-testid="folder-dialog-submit">{{ folderDialog.confirmText }}</el-button><el-button :disabled="folderBusy" @click="folderDialog.visible = false">取消</el-button></div>
      </form>
    </el-dialog>

    <el-dialog v-model="documentDialog.visible" :title="documentDialog.heading" width="440px" :close-on-click-modal="false" class="cyber-kb-dialog">
      <p role="alert" v-if="error">{{ error }}</p>
      <form class="knowledge-dialog-form" @submit.prevent="submitDocumentDialog">
        <label v-if="documentDialog.mode === 'rename'">资料新标题<input v-model="documentDialog.newTitle" maxlength="200" :disabled="documentBusy" aria-label="资料新标题" placeholder="请输入新的资料标题"></label>
        <div class="cyber-actions"><el-button type="primary" native-type="submit" :loading="documentBusy" data-testid="document-dialog-submit">{{ documentDialog.confirmText }}</el-button><el-button :disabled="documentBusy" @click="documentDialog.visible = false">取消</el-button></div>
      </form>
    </el-dialog>
  </div>
</template>
<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Refresh, FolderAdd, Upload, Files, Search, List, Delete, Grid, Collection, Folder, FolderOpened, ArrowLeft } from '@element-plus/icons-vue'
import { cyberApi } from '@/shared/api'
import PagerBar from '@/shared/PagerBar.vue'
import { kindLabels, stateLabels, flattenFolders, findFolder } from './cyberAdmin'
import { project, indexFolders, experts, ready, status } from './kbWorkspace'
import KnowledgeLab from './KnowledgeLab.vue'
import KnowledgeGovernance from './KnowledgeGovernance.vue'
const managed=ref(null),lab=ref(false)
async function openManaged(id){
  try{managed.value=await cyberApi.document(id);lab.value=false}
  catch(e){ElMessage.error(e.message)}
}
import KnowledgeArt from './KnowledgeArt.vue'
import KnowledgeUpload from './KnowledgeUpload.vue'
import KnowledgeDetail from './KnowledgeDetail.vue'
import KnowledgeTest from './KnowledgeTest.vue'

const workspace=ref(null), compact=ref(false)
let layoutObserver
const tab=ref(0), scope=ref(''), target=ref(null), overview=ref(null), folders=ref([]), folderSelection=ref('all')
const keyword=ref(''), appliedKeyword=ref(''), directoryQuery=ref(''), deep=ref(false)
const order=ref('updated'), state=ref(''), ext=ref(''), expanded=ref(true), treeOpen=ref(false)
const documents=ref([]), count=ref(0), page=ref(1), pageSize=ref(20), chosen=ref([])
const upload=ref(), detail=ref(), treeRef=ref(), error=ref(''), message=ref('')
const documentBusy=ref(false), folderBusy=ref(false), loading=ref(false)
const folderDialog=reactive({visible:false}),documentDialog=reactive({visible:false})
const destination=reactive({visible:false,items:[]})
const stats = computed(()=>Object.fromEntries(Object.keys(kindLabels).map(k=>{
  const groups=overview.value?.groups.filter(g=>g.kind===k)||[]
  return [k,{total:groups.reduce((a,g)=>a+g.total,0),ready:groups.reduce((a,g)=>a+g.ready,0)}]
})))
const total=computed(()=>overview.value?.unique??Object.values(stats.value).reduce((n,s)=>n+s.total,0))
const rootCount=computed(()=>!scope.value&&overview.value?.root_unique!=null?overview.value.root_unique:overview.value?.groups.filter(g=>!g.folder_id&&(!scope.value||scope.value===g.kind)).reduce((n,g)=>n+g.total,0)||0)
const paths=computed(()=>indexFolders(folders.value))
const path=id=>paths.value.get(id)?.map(f=>f.name).join(' / ')||'根目录'
const trail=computed(()=>paths.value.get(folderSelection.value)||[])
const selectedFolder=computed(()=>trail.value.at(-1))
const currentKey=computed(()=>scope.value+'-'+(selectedFolder.value?.id||0))
const treeKey=computed(()=>expanded.value+'-'+!!directoryQuery.value)
function decorate(nodes,k){
  return nodes.map(n=>({...n,key:k+'-'+n.id,scope:k,children:decorate(n.children,k)}))
}
const treeData=computed(()=>Object.entries(kindLabels).map(([k,name])=>({
  key:k+'-0', name, scope:k,root:true,total:stats.value[k].total,
  children:decorate(project(folders.value,overview.value,k,name.includes(directoryQuery.value)?'':directoryQuery.value),k)
})).filter(n=>n.children.length||n.name.includes(directoryQuery.value)))
const subdirs=computed(()=>{
  if(tab.value||folderSelection.value==='root'||deep.value||appliedKeyword.value||ext.value||state.value||page.value!==1)return []
  const nodes=project(folders.value,overview.value,scope.value)
  return selectedFolder.value?findFolder(nodes,folderSelection.value)?.children||[]:scope.value?nodes:[]
})
const rows=computed(()=>[...subdirs.value.map(f=>({...f,dir:true,title:f.name})),...documents.value])
const emptyText=computed(()=>appliedKeyword.value?'未找到匹配的资料':tab.value===3?'回收站为空':tab.value===2?'暂无处理任务':'暂无资料，请先上传文件')
function options(k){return flattenFolders(project(folders.value,overview.value,k))}
const folderDialogOptions=computed(()=>{
  const id=folderDialog.folder?.id
  const k=folderDialog.mode==='create'?folderDialog.scope:overview.value?.scopes[id]
  return options(k).filter(n=>(k||!overview.value?.scopes[n.id])&&(!id||!paths.value.get(n.id)?.some(a=>a.id===id)))
})
function toggleTree(){expanded.value=!expanded.value;directoryQuery.value=''}
function day(s){return s?new Date(s).toLocaleDateString('sv-SE',{timeZone:'Asia/Shanghai'}):'—'}
function nodeClick(n){enter(n.scope,n.id||'all')}
function up(){enter(folderSelection.value==='all'?'':scope.value,selectedFolder.value?.parent_id||'all')}
function clearFilters(){
  chosen.value=[];page.value=1;state.value=ext.value=keyword.value=appliedKeyword.value=''
  deep.value=false;treeOpen.value=false;message.value=''
}
function enter(k,id='all'){
  tab.value=0;scope.value=k;folderSelection.value=id;clearFilters()
  load()
}
function switchTab(i){
  clearFilters();tab.value=i;target.value=null;error.value=''
  loadAll()
}
function searchAll(){scope.value='';folderSelection.value='all';search()}
function search(){appliedKeyword.value=keyword.value.trim();resetList()}
function resetList(){page.value=1;load()}
function changePageSize(size){pageSize.value=size;resetList()}
function go(n){page.value=n;load()}
function edit(row){upload.value.open(row.kind,row.folder_id,row)}
function test(row){switchTab(1);target.value=row}
function locate(...args){detail.value.open(...args)}
function saved(k,dir,n){
  enter(k,dir||'all');refreshOverview();message.value='已保存 '+n+' 份资料，可在处理任务中查看解析状态。'
}
let generation=0,overviewSeq=0,timer
async function refreshOverview(){
  const ticket=++overviewSeq
  try{
    const [meta,tree]=await Promise.all([cyberApi.overview(),cyberApi.folders()])
    if(ticket!==overviewSeq)return
    overview.value=meta;folders.value=tree.folders
    if(typeof folderSelection.value==='number'&&!selectedFolder.value)folderSelection.value='all'
  }catch(e){if(ticket===overviewSeq)error.value=e.message}
}
async function load(quiet=false){
  const ticket=++generation
  if(tab.value===1){loading.value=false;return}
  if(!quiet){loading.value=true;error.value='';documents.value=[];chosen.value=[]}
  const params={page:page.value,page_size:pageSize.value}
  if(state.value)params.state=state.value
  if(tab.value!==2){
    if(tab.value===3){params.trash=1;params.order='trash'}
    else{
      if(scope.value)params.kind=scope.value
      if(folderSelection.value!=='all')params.folder_id=folderSelection.value
      else if(scope.value&&!deep.value&&!appliedKeyword.value&&!state.value&&!ext.value)params.folder_id='root'
      if(deep.value||appliedKeyword.value)params.deep=1
      if(order.value)params.order=order.value
    }
    if(appliedKeyword.value){params.q=appliedKeyword.value;params.body=1}
    if(ext.value)params.ext=ext.value
  }
  try{
    const data=await (tab.value===2?cyberApi.tasks(params):cyberApi.documents(params))
    if(ticket!==generation)return
    count.value=data.count
    if(page.value>1&&!data.results.length){page.value=Math.max(1,Math.ceil(count.value/pageSize.value));return load()}
    documents.value=data.results
  }catch(e){if(ticket===generation)error.value=e.message}
  finally{if(ticket===generation)loading.value=false}
}
async function loadAll(){await Promise.all([refreshOverview(),load()])}
async function poll(){
  if(!lab.value&&!managed.value&&!document.hidden&&!loading.value&&!documentBusy.value&&!chosen.value.length&&!destination.visible&&
     (tab.value===2||overview.value?.pending||documents.value.some(r=>r.state==='QUEUED'))){
    await Promise.all([refreshOverview(),load(true)])
  }
  if(timer)timer=setTimeout(poll,4500)
}
onMounted(()=>{
  if(typeof ResizeObserver!=='undefined'){
    layoutObserver=new ResizeObserver(([entry])=>{compact.value=entry.contentRect.width<620})
    layoutObserver.observe(workspace.value)
  }
  loadAll()
  timer=setTimeout(poll,4500)
})
onBeforeUnmount(()=>{layoutObserver?.disconnect();clearTimeout(timer);timer=null;generation++;overviewSeq++})

const labels={govern:'文档治理',detail:'查看资料',chunks:'查看切片',edit:'编辑资料',rename:'重命名',move:'移动到',copy:'复制到',
  pause:'暂停检索',resume:'恢复检索',trash:'移入回收站',restore:'恢复',purge:'彻底删除',retry:'重新解析',
  cancel:'取消处理',test:'检索测试',renameFolder:'重命名文件夹',moveFolder:'移动文件夹',deleteFolder:'删除文件夹',child:'新建子目录'}
function selectable(row){return !row.dir}
function actions(row){
  if(row.dir)return ['child','renameFolder','moveFolder','deleteFolder']
  if(tab.value===3)return row.state==='TRASHED'?['restore','purge']:['purge']
  if(tab.value===2)return ['detail',...(row.state==='QUEUED'?['cancel']:['edit','retry'])]
  return ['detail','govern','chunks','edit','rename','move',...(row.state==='READY'?['copy',...(row.active===false?['resume']:ready(row)?['pause','test']:['pause'])]:[]),
    row.state==='QUEUED'?'cancel':'retry','trash']
}
function command(key,row){
  const fn={govern:()=>{managed.value=row},detail:()=>detail.value.open(row),chunks:()=>detail.value.open(row,2),edit:()=>edit(row),test:()=>test(row),
    rename:()=>openRenameDocument(row),child:()=>openCreateFolder(row.id),renameFolder:()=>openRenameFolder(row),
    moveFolder:()=>openMoveFolder(row),deleteFolder:()=>removeFolder(row)}
  if(fn[key])fn[key]()
  else action(key,[row])
}
async function action(key,items){
  if(documentBusy.value)return
  error.value='';message.value=''
  if(key==='move'&&items.some(row=>Object.keys(row.locations||{}).length>1)){
    if(items.length===1)managed.value=items[0]
    else error.value='所选资料含多库共享文档，请在「文档治理」中分别调整各库位置。'
    return
  }
  if(['move','copy','restore'].includes(key)){
    Object.assign(destination,{visible:true,action:key,items:[...items],kind:items[0].kind,folder:items[0].folder_id??'',original:key==='restore'})
    return
  }
  const warning={trash:'所有关联库将同时停止检索，可在回收站恢复。',purge:'原文件和索引将永久删除，无法撤销。',retry:'当前索引将停止使用，重新解析可能产生费用。',cancel:'将停止发布结果，已发出的模型请求可能仍会计费。',resume:'请确认资料版本和使用范围。',pause:'暂停后专家将无法检索这些资料。'}
  try{
    await ElMessageBox.confirm(items.slice(0,3).map(d=>d.title).join('、')+'（共 '+items.length+' 份）'+warning[key],
      labels[key],{type:'warning',confirmButtonText:'确认'+labels[key],cancelButtonText:'取消'})
  }catch{return}
  await bulk(key,items,key==='purge'?{confirm:'PURGE'}:{})
}
async function applyDestination(){
  const d=destination
  await bulk(d.action,d.items,d.original?{}:{kind:d.kind,folder_id:d.folder||null})
}
async function bulk(key,items,params){
  if(documentBusy.value)return
  documentBusy.value=true;error.value=''
  try{
    const result=await cyberApi.bulk({action:key,items:items.map(({id,version})=>({id,version})),...params})
    destination.visible=false
    if(params.kind){tab.value=0;scope.value=params.kind;folderSelection.value=params.folder_id||'all';clearFilters()}
    await loadAll()
    message.value=labels[key]+' · 已提交 '+result.ids.length+' 份资料'+(key==='copy'?'，副本已暂停检索。':'')
  }catch(e){error.value=e.message}
  finally{documentBusy.value=false}
}
function openCreateFolder(parentId = null) {
  error.value = ''; folderDialog.mode = 'create'; folderDialog.folder = null; folderDialog.name = ''
  const preferred = parentId ?? (typeof folderSelection.value === 'number' ? folderSelection.value : '')
  folderDialog.scope = scope.value
  folderDialog.parentId = preferred ?? ''
  folderDialog.heading = '新建文件夹'; folderDialog.confirmText = '确认创建'; folderDialog.visible = true
}
function openRenameFolder(folder) {
  error.value = ''; folderDialog.mode = 'rename'; folderDialog.folder = folder; folderDialog.name = folder.name
  folderDialog.parentId = folder.parent_id ?? ''; folderDialog.heading = '重命名文件夹'; folderDialog.confirmText = '保存名称'; folderDialog.visible = true
}
function openMoveFolder(folder) {
  error.value = ''; folderDialog.mode = 'move'; folderDialog.folder = folder; folderDialog.name = folder.name
  folderDialog.parentId = folder.parent_id ?? ''; folderDialog.heading = '移动文件夹'; folderDialog.confirmText = '确认移动'; folderDialog.visible = true
}
async function submitFolderDialog() {
  if (folderBusy.value) return
  error.value = ''; message.value = ''
  const parentId = folderDialog.parentId === '' || folderDialog.parentId === null || folderDialog.parentId === undefined ? null : Number(folderDialog.parentId)
  if (folderDialog.mode === 'rename') {
    if (!folderDialog.name.trim()) { error.value = '请填写文件夹名称。'; return }
    folderBusy.value = true
    try { await cyberApi.updateFolder(folderDialog.folder.id, { expected_version: folderDialog.folder.version, name: folderDialog.name.trim() }); folderDialog.visible = false; await loadAll(); message.value = '文件夹已重命名。' }
    catch (reason) { error.value = reason.message }
    finally { folderBusy.value = false }
    return
  }
  if (folderDialog.mode === 'move') {
    if (parentId === folderDialog.folder.id) { error.value = '不能移动到自身或其子文件夹'; return }
    folderBusy.value = true
    try { await cyberApi.updateFolder(folderDialog.folder.id, { expected_version: folderDialog.folder.version, parent_id: parentId }); folderDialog.visible = false; await loadAll(); message.value = '文件夹已移动。' }
    catch (reason) { error.value = reason.message }
    finally { folderBusy.value = false }
    return
  }
  if (!folderDialog.name.trim()) { error.value = '请填写文件夹名称。'; return }
  folderBusy.value = true
  try {
    const created = await cyberApi.createFolder({ name: folderDialog.name.trim(), parent_id: parentId, scope:folderDialog.scope })
    clearFilters(); scope.value = folderDialog.scope
    folderDialog.visible = false; folderSelection.value = created.parent_id ?? 'all'; page.value = 1
    await loadAll(); message.value = '文件夹已创建。'
  } catch (reason) { error.value = reason.message }
  finally { folderBusy.value = false }
}
async function removeFolder(folder) {
  if (folderBusy.value) return
  error.value = ''; message.value = ''
  try { await ElMessageBox.confirm(`删除文件夹“${folder.name}”？仅空文件夹可删除。`, '删除文件夹', { type: 'warning', confirmButtonText: '确认删除', cancelButtonText: '取消' }) } catch { return }
  folderBusy.value = true
  try { await cyberApi.deleteFolder(folder.id, { expected_version: folder.version }); folderSelection.value = folder.parent_id ?? 'all'; page.value = 1; await loadAll(); message.value = '文件夹已删除。' }
  catch (reason) { error.value = reason.message }
  finally { folderBusy.value = false }
}
function openRenameDocument(row) { error.value = ''; documentDialog.mode = 'rename'; documentDialog.row = row; documentDialog.newTitle = row.title; documentDialog.folderId = ''; documentDialog.heading = '重命名资料'; documentDialog.confirmText = '保存名称'; documentDialog.visible = true }
async function submitDocumentDialog() {
  if (documentBusy.value || !documentDialog.row) return
  const row = documentDialog.row
  error.value = ''; message.value = ''
  if (documentDialog.mode === 'rename') {
    if (!documentDialog.newTitle.trim()) { error.value = '请填写资料标题。'; return }
    documentBusy.value = true
    try { await cyberApi.renameDocument(row.id, { title: documentDialog.newTitle.trim(), expected_version: row.version }); documentDialog.visible = false; await loadAll(); message.value = '资料已重命名。' }
    catch (reason) { error.value = reason.message }
    finally { documentBusy.value = false }
    return
  }
}
</script>
<style src="./cyberAdmin.css"></style>
<style src="./kbWorkspace.css"></style>
