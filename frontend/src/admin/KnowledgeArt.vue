<template>
  <svg class="kb-art" viewBox="0 0 122 105" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true"><path opacity=".11" fill="currentColor" d="M6 71l49-26 60 28-51 27z"/><path opacity=".48" d="M93 14v10m-5-5h10M13 43v6m-3-3h6M19 84h2m78-37h3"/>
    <g v-if="kind === 'GENERAL'"><path d="M26 67V36l22-12 22 12v31L48 80zM48 48v32M26 36l22 12 22-12M59 73V46l17-9 16 9v26L76 81zM59 46l17 9 16-9M76 55v26" fill="currentColor" fill-opacity=".35"/><path d="M33 48l8 4m-8 5 8 4m-8 5 8 4M65 57l6 3m-6 5 6 3m11-9 5-3m-5 11 5-3M48 24V12m-5 4h10"/></g>
    <g v-if="kind === 'CASE'"><path d="M25 67V25l12-5 16 9 8 12 35 18v33z" fill="currentColor" fill-opacity=".6"/><path d="M37 66V17l54 27v46z" fill="var(--surface)"/><path d="M44 28l38 19M44 35l38 19M44 42l28 14"/><path d="M25 67l-7-37 18 9 7 10 45 22 8 21z" fill="currentColor" fill-opacity=".87"/><path d="M30 49l16 8" stroke="var(--surface)" stroke-width="3"/></g>
    <g v-if="kind === 'LAW'"><path d="M18 65l45-22 39 19-45 23zM18 65v7l39 21 45-23v-8M57 85v8" fill="currentColor" fill-opacity=".25"/><path d="M58 65V13M34 36l48-24M46 72l24-12M33 36L19 58h28zM82 12L68 35h28z"/><path d="M19 58q14 22 28 0zM68 35q14 22 28 0z" fill="currentColor"/><circle cx="58" cy="24" r="4" fill="var(--surface)"/></g>
  </svg>
</template>
<script setup>
defineProps({ kind: String })
</script>
