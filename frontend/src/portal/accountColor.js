const colors = ['var(--accent)', 'var(--accent-2)', 'var(--success)', 'var(--warning)', 'var(--muted)']

export const accountColor = index => colors[index % colors.length]
