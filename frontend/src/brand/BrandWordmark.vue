<template>
  <svg :class="{ 'maple-name': !theme }" :viewBox="theme ? '0 0 436 170' : '0 0 436 100'"
       role="img" :aria-label="theme ? BRAND_NAME + ' ' + BRAND_ENGLISH : BRAND_NAME" focusable="false">
    <title>{{ BRAND_NAME }}</title>
    <defs v-if="theme">
      <linearGradient :id="id + '-silver'" x2="0" y2="1">
        <stop :stop-color="colors.silver[0]" />
        <stop offset=".52" :stop-color="colors.silver[1]" />
        <stop offset="1" :stop-color="colors.silver[2]" />
      </linearGradient>
    </defs>
    <g :id="id + '-ink'">
      <g :transform="`translate(15 ${theme ? 13 : 0}) skewX(-8)`" :fill="ink">
        <path v-for="(path, i) of characters" :key="i" :transform="`translate(${106 * i} 0)`" :d="path" />
      </g>
      <g v-if="theme" transform="translate(0 139)" :fill="colors.subtitle[theme]">
        <path d="M6 3H63L57 15H0Z M375 3H432L426 15H369Z" />
        <text x="79" y="20" textLength="273" lengthAdjust="spacingAndGlyphs" font-family="Arial,sans-serif"
              font-size="29" font-weight="800" letter-spacing="7" font-style="italic">{{ BRAND_ENGLISH }}</text>
      </g>
    </g>
    <template v-if="sweep">
      <defs>
        <mask :id="id + '-mask'" mask-type="alpha"><use :href="'#' + id + '-ink'" /></mask>
        <linearGradient :id="id + '-light'">
          <stop :class="sweep + '-sweep-edge'" offset="0" /><stop :class="sweep + '-sweep-soft'" offset=".4" />
          <stop :class="sweep + '-sweep-core'" offset=".5" /><stop :class="sweep + '-sweep-soft'" offset=".6" />
          <stop :class="sweep + '-sweep-edge'" offset="1" />
        </linearGradient>
      </defs>
      <g :mask="`url(#${id}-mask)`">
        <rect :class="sweep + '-letter-sweep'" width="96" height="170" :fill="`url(#${id}-light)`" />
      </g>
    </template>
  </svg>
</template>

<script setup>
import { computed, useId } from 'vue'
import { BRAND_NAME, BRAND_ENGLISH, WORDMARK_COLORS as colors } from './brand'

// 登录页显示中英文，窄顶栏和侧栏仅显示四字字标。
const props = defineProps({ theme: String, sweep: String })
const id = useId()
const ink = computed(() => !props.theme ? 'currentColor' : props.theme === 'bento' ? colors.navy : `url(#${id}-silver)`)
const characters = [
 'M42 1H57L61 7H94V24H82V16H18V24H6V7H44Z M20 20H80V27H20Z M15 31H85V38H15Z M5 42H95V50H5Z M29 17H41V47H29Z M59 17H71V47H59Z M24 48H40L20 65H1Z M60 48H76L99 65H80Z M23 56H77V79H65V64H35V79H23Z M44 68H57V75L69 80L90 88V99L51 85L27 97H5L39 80L44 75Z',
 'M11 3H24V28H34V40H24V97H11V40H1V28H11Z M36 10H60V2H72V10H81L77 3H89L94 10H97V19H72V23H94V60H83V31H72V60H60V31H48V60H37V23H60V19H36Z M45 36H89V43H45Z M45 48H89V55H45Z M32 64H75V59H88V64H98V74H88V90L81 97H62L58 87H75V74H32Z M38 77H52L60 90H46Z',
 'M20 4H36L18 33H26L33 22H48L20 60L43 56V68L3 75V63L18 44H3V34Z M3 84L39 75V87L3 97Z M50 12H95V25H79V81H98V94H45V81H64V25H50Z',
 'M15 3H27V20H39V32H27V35L39 51V68L27 53V97H15V57L2 78V56L14 32H1V20H15Z M41 7H94V82L99 88V98H91L83 89V18H51V73L44 97H32L41 70Z M53 25H63L68 41L73 25H81L73 52L82 81H72L67 65L61 81H51L62 52Z'
]
</script>
