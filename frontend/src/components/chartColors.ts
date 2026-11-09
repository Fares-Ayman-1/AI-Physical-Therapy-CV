// Chart colours from the design tokens (read once per page).
export function chartColors() {
  const css = getComputedStyle(document.documentElement)
  const read = (name: string, fallback: string) => css.getPropertyValue(name).trim() || fallback
  return {
    rom: read('--chart-rom', '#2F5E9E'),
    target: read('--chart-target', '#E9A25A'),
    score: read('--chart-score', '#1B2B4A'),
    pain: read('--chart-pain', '#B3261E'),
    grid: read('--chart-grid', '#E3E8EF'),
    muted: read('--color-muted', '#5A6577'),
    good: read('--color-good', '#1F7A4D'),
    error: read('--color-error', '#B3261E'),
  }
}
