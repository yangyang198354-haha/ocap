import { computed } from 'vue'
import { useThemeStore } from '@/store/theme'

export function useAccountTheme() {
  const theme = useThemeStore()
  const current = computed(() => theme.list.find(t => t.key === theme.current))
  const accent = computed(() => current.value.tokens['--accent-text'])
  const icons = computed(() => {
    function icon(path, color = accent.value) {
      const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`
      return { backgroundImage: 'url("data:image/svg+xml,' + encodeURIComponent(svg) + '")' }
    }
    return {
      gear: icon('M9 4l1-2h4l1 2 2 1 3-.1 2 4-2 2v2l2 2-2 4-3-.1-2 1-1 2h-4l-1-2-2-1-3 .1-2-4 2-2v-2L2 9l2-4 3 .1z M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0', current.value.tokens['--text']),
      shield: icon('M12 2l9 4v5q0 7-9 11Q3 18 3 11V6z M8 12l3 3 5-6'),
      colors: icon('M12 2a10 10 0 0 0 0 20q4 0 2-4t4-4q5 0 4-5Q20 2 12 2z M7 9h.1M12 6h.1M17 8h.1M6 14h.1'),
      housing: icon('M2 21h20M5 21V3h10v18M15 9h5v12M8 7h.5M11 7h.5M8 11h.5M11 11h.5M9 21v-5h2v5'),
      verification: icon('M2 5h20v14H2z M10 11a2 2 0 1 1-4 0 2 2 0 1 1 4 0 M5 16q3-4 6 0 M14 10h5m-5 4h3', current.value.tokens['--success']),
      residents: icon('M11 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M1 20q0-6 6-6t6 6M15 5q6 3 0 7m1 2q6 0 6 6', current.value.tokens['--warning']),
      user: icon('M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0 M4 21q0-7 8-7t8 7', current.value.tokens['--text']),
      edit: icon('M4 16L17 3l4 4L8 20l-5 1z M14 6l4 4M13 21h8', current.value.tokens['--on-accent']),
      eye: icon('M2 12Q12-3 22 12Q12 27 2 12z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0'),
      eyeOff: icon('M3 3l18 18 M10.6 10.6a2 2 0 0 0 2.8 2.8 M9.9 5.2A11 11 0 0 1 12 5c7 0 10 7 10 7a17 17 0 0 1-3.1 4.1 M6.2 6.2A17 17 0 0 0 2 12s3 7 10 7a11 11 0 0 0 5.8-1.8'),
      pen: icon('M4 16L17 3l4 4L8 20l-5 1z M14 6l4 4M13 21h8'),
      lock: icon('M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3')
    }
  })
  return { theme, current, accent, icons }
}
