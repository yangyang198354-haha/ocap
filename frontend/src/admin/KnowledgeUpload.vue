<template>
  <el-dialog v-model="visible" :title="editing?'编辑资料':'上传资料'" width="min(580px,94vw)" :close-on-click-modal="false" :show-close="!busy" :close-on-press-escape="!busy" destroy-on-close>
    <form class="kb-ui kb-stack" @submit.prevent="save">
      <div v-if="shared" class="kb-hint">这是多库共享资料，替换原件将在所有关联库生效。这里显示主库目录，各库位置请在「文档治理」中调整。</div>
      <div class="kb-pair">
        <label>资料分类<select aria-label="资料分类" v-model="kind" :disabled="busy||shared" @change="folder=''">
          <option v-for="(name,key) in kindLabels" :key="key" :value="key">{{ name }}</option>
        </select></label>
        <label>所属文件夹<select aria-label="所属文件夹" v-model="folder" :disabled="busy||shared">
          <option value="">根目录</option>
          <option v-for="f in options(kind)" :key="f.id" :value="f.id">{{ f.label }}</option>
        </select></label>
      </div>
      <div class="kb-hint">关联专家　{{ experts[kind] }} · {{ kind }} <strong v-if="editing && editing.kind!==kind">保存后检索范围将变化</strong></div>
      <label class="kb-drop" @dragover.prevent @drop.prevent="choose($event.dataTransfer.files)">
        <el-icon :size="28"><UploadFilled/></el-icon>
        <b>{{ editing?'拖入或选择替换文件（可选）':'拖入或选择多份资料' }}</b>
        <small>{{ kind==='CASE'?'PDF、DOCX':'PDF、DOCX、PNG、JPG、JPEG、TXT（UTF-8）' }} · 每份不超过 10 MiB</small>
        <input type="file" aria-label="选择文件" :disabled="busy" :multiple="!editing" :accept="kind==='CASE'?'.pdf,.docx':'.pdf,.docx,.png,.jpg,.jpeg,.txt'" @change="choose($event.target.files);$event.target.value=''">
      </label>
      <div v-for="(item,i) in files" :key="i" class="kb-stack">
        <div class="kb-line"><small>{{ item.file.name }} · {{ Math.ceil(item.file.size/1024) }} KB</small>
          <button v-if="!busy" class="kb-link" type="button" @click="files.splice(i,1)">移除</button>
        </div>
        <input v-if="!editing" v-model="item.title" :disabled="busy" aria-label="资料标题" maxlength="200" placeholder="资料标题">
        <span v-if="item.error" role="alert">{{ item.error }}</span>
      </div>
      <label v-if="editing">资料标题<input v-model="title" maxlength="200" aria-label="资料标题" :disabled="busy"></label>
      <label>业务版本（选填）<input v-model="edition" :disabled="busy" maxlength="60" placeholder="例如 V3.2"></label>
      <label>备注（选填）<textarea v-model="note" maxlength="500" :disabled="busy" rows="2" placeholder="可记录资料来源、适用范围和生效情况"></textarea></label>
      <small>资料日期自动记录为上传当天。{{ editing?'替换文件将重新解析，原件会被替换。仅修改资料信息会保留现有索引。':'上传后自动排队解析，可在处理任务中查看。' }}</small>
      <p role="alert" v-if="error">{{ error }}</p>
      <div class="kb-line"><el-button :disabled="busy" @click="visible=false">取消</el-button>
        <el-button type="primary" :loading="busy" native-type="submit" data-testid="save-document">{{ busy?progress:editing?'保存修改':'确认上传'+(files.length?' '+files.length+' 份':'') }}</el-button>
      </div>
    </form>
  </el-dialog>
</template>
<script setup>
import {computed,ref} from 'vue'
import {UploadFilled} from '@element-plus/icons-vue'
import {ElMessageBox} from 'element-plus'
import {cyberApi} from '@/shared/api'
import {kindLabels} from './cyberAdmin'
import {experts} from './kbWorkspace'
defineProps({options:Function})
const emit=defineEmits(['saved'])
const editing=ref(null),kind=ref('GENERAL'),folder=ref(''),title=ref(''),edition=ref(''),note=ref('')
const shared=computed(()=>Object.keys(editing.value?.locations||{}).length>1)
const visible=ref(false),files=ref([]),busy=ref(false),error=ref(''),progress=ref('')
function open(scope,dir,row=null){
  editing.value=row;kind.value=row?.kind||scope||'GENERAL';folder.value=row?row.folder_id??'':dir??''
  title.value=row?.title||'';edition.value=row?.edition||'';note.value=row?.note||''
  files.value=[];error.value='';visible.value=true
}
defineExpose({open})
function choose(list){
  if(busy.value)return
  error.value=''
  if(editing.value&&list.length>1){error.value='替换时请选择一个文件';return}
  const values=Array.from(list,file=>({file,title:file.name.replace(/\.[^.]+$/,'').slice(0,200),error:''}))
  files.value=editing.value?values:[...files.value,...values]
}
async function save(){
  if(busy.value)return
  const row=editing.value
  error.value=''
  if(!row&&!files.value.length){error.value='请选择文件';return}
  if(row&&!title.value.trim()){error.value='请填写资料标题';return}
  if(row&&(row.kind!==kind.value||files.value.length)){
    try{await ElMessageBox.confirm('替换原件会重建索引，变更分类会改变使用专家。确认保存？','确认变更')}catch{return}
  }
  busy.value=true
  const items=files.value.length?files.value:[{}], failed=[]
  for(const [i,item] of items.entries()){
    progress.value='提交 '+(i+1)+' / '+items.length
    try{
      const file=item.file
      if(file&&kind.value==='CASE'&&!/\.(pdf|docx)$/i.test(file.name))throw Error('案件材料仅支持 PDF、Word（DOCX）')
      if(file&&(!/\.(pdf|docx|txt|png|jpe?g)$/i.test(file.name)||file.size>10485760))throw Error('请检查文件格式和大小')
      const name=(row?title.value:item.title).trim()
      if(!name)throw Error('请填写资料标题')
      const data=new FormData()
      for(const [k,v] of Object.entries({title:name,kind:kind.value,folder_id:folder.value,edition:edition.value,note:note.value}))data.append(k,v)
      if(file)data.append('file',file)
      if(row){
        data.append('expected_revision',row.revision);data.append('expected_version',row.version)
        await cyberApi.update(row.id,data)
      }else await cyberApi.upload(data)
    }catch(e){item.error=e.message;failed.push(item)}
  }
  const saved=items.length-failed.length
  busy.value=false
  if(saved)emit('saved',kind.value,folder.value,saved)
  if(!failed.length)visible.value=false
  else{
    error.value=failed.length===1?failed[0].error:'已保留 '+failed.length+' 个失败项，可单独重试'
    files.value=failed.filter(i=>i.file)
  }
}
</script>
