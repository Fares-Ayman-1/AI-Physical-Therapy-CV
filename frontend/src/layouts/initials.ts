/** "Dr. Salma Adel" gives "SA"; titles ending in a dot are skipped. */
export function initials(fullName: string): string {
  const words = fullName.split(/\s+/).filter((w) => w && !w.endsWith('.'))
  if (words.length === 0) return ''
  const first = words[0][0]
  const last = words.length > 1 ? words[words.length - 1][0] : ''
  return (first + last).toUpperCase()
}
