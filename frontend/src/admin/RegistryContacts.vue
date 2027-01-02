<template>
  <div v-if="!owners?.length"><span class="registry-issue">未登记业主</span></div>
  <div v-else class="contacts">
    <div v-for="(owner, index) in owners" :key="owner.id ?? index" class="contact">
      <span>{{ owner.name || '姓名未登记' }}</span>
      <span v-if="owner.phones?.length" class="numbers">
        <span v-for="phone in owner.phones" :key="phone">{{ phone }}</span>
      </span>
      <span v-else><span class="registry-issue">缺少电话</span></span>
    </div>
  </div>
</template>

<script setup>
defineProps({ owners: Array })
</script>

<style scoped>
.contacts { min-width:0; }
.contact { display:grid; grid-template-columns:var(--contact-cols, minmax(0, 1fr) minmax(112px, 1.15fr)); gap:8px; overflow-wrap:anywhere; align-items:baseline; }
.contact + .contact { margin-top:5px; padding-top:5px; border-top:1px dashed var(--line); }
.numbers { display:grid; font:14px/1.55 var(--mono); color:var(--text); }
.registry-issue { display:inline-block; color:var(--warning); background:var(--warning-bg); font-size:12px; padding:1px 7px; border-radius:var(--radius-sm); }
</style>
