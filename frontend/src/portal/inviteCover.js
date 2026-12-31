const covers = import.meta.glob('../assets/invite/*.jpg', { eager: true, import: 'default' })

export function inviteCover(theme, kind) {
  return covers[`../assets/invite/${theme}-${kind}.jpg`] || covers[`../assets/invite/bento-${kind}.jpg`]
}
