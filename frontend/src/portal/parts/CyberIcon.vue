<template>
  <svg aria-hidden="true" viewBox="0 0 24 24">
    <path :d="icons[name]" :stroke-width="name === 'more' ? 3.5 : undefined" :fill="name === 'stop' ? 'currentColor' : 'none'" />
  </svg>
</template>

<script setup>
defineProps({ name: { type: String, required: true } })
const icons={
 panel:'M4 3h16q1 0 1 1v16q0 1-1 1H4q-1 0-1-1V4q0-1 1-1M9 3v18M6 8h.1M6 12h.1',
 plus:'M12 4v16M4 12h16',
 x:'M5 5l14 14m0-14L5 19',
 edit:'M20 13v6q0 2-2 2H5q-2 0-2-2V6q0-2 2-2h6M10 14l1-4 8-8 3 3-8 8z',
 search:'M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0Zm-2 6 6 6',
 home:'M3 10l9-8 9 8v10H15v-7H9v7H3z',
 more:'M5 12h.1M12 12h.1M19 12h.1',
 doc:'M5 2h10l4 4v16H5zM14 2v5h5M9 11h6M9 15h5',
 wallet:'M21 7H5a2 2 0 0 1 0-4h13v4M3 5v13q0 2 2 2h16zM21 11h-5a2.5 2.5 0 0 0 0 5h5M16 13.5h.2',
 book:'M12 6Q8 3 2 4v15q6-1 10 2 4-3 10-2V4q-6-1-10 2v15',
 time:'M3 11a9 9 0 1 1 2 7M3 5v6h6M12 7v5l4 2',
 chat:'M21 5v12a2 2 0 0 1-2 2H9l-6 3V5q0-2 2-2h14q2 0 2 2ZM7 9h10M7 13h6',
 spark:'M10 3Q10 12 1 13q9 1 9 10 1-9 10-10Q11 12 10 3ZM19 1v7M15.5 4.5h7',
 refresh:'M20 10a8 8 0 0 0-14-4L3 9m0-6v6h6M4 14a8 8 0 0 0 14 4l3-3m0 6v-6h-6',
 diag:'M5 19 19 5M6 5h13v13',
 next:'M9 5l7 7-7 7',
 down:'M5 9l7 7 7-7',
 mic:'M9 5a3 3 0 0 1 6 0v7a3 3 0 0 1-6 0zM5 10v2a7 7 0 0 0 14 0v-2M12 19v3M9 22h6',
 send:'M12 20V4m-7 7 7-7 7 7',
 stop:'M6 6h12v12H6z',
 ok:'M4 12l5 5L20 6',
 copy:'M8 8h13v13H8zM15 5V3H3v12h2',
 user:'M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM4 21q0-7 8-7t8 7',
 orbit:'M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0ZM4 12C-6 22 17 14 22 7q1-3-5-1',
 scale:'M12 3v17M6 21h12M3 6l9-2 9 2M5 6l-4 9q4 4 8 0L5 6m14 0-4 9q4 4 8 0l-4-9M1 15h8M15 15h8',
 bell:'M4 17h16l-2-4V9a6 6 0 0 0-12 0v4zM10 21h4M12 2v1',
 chart:'M3 3v18h18M8 16v-6m5 6V5m5 11V8',

}
</script>
