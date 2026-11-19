// Times are shown in Vietnam's zone (+07:00, no daylight saving) whatever the browser's zone.

const ZONE = 'Asia/Ho_Chi_Minh'

function parts(iso: string): Record<string, string> {
  const formatter = new Intl.DateTimeFormat('en-GB', {
    timeZone: ZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
  })
  return Object.fromEntries(formatter.formatToParts(new Date(iso)).map((part) => [part.type, part.value]))
}

export function formatDateTime(iso: string): string {
  const p = parts(iso)
  return `${p.day}/${p.month}/${p.year} ${p.hour}:${p.minute}:${p.second}`
}

export function formatDate(iso: string): string {
  const p = parts(iso)
  return `${p.day}/${p.month}/${p.year}`
}

/** The day, YYYY-MM-DD, in +07:00: the form of the API's date filters and daily counts. */
export function vietnamDay(iso: string): string {
  const p = parts(iso)
  return `${p.year}-${p.month}-${p.day}`
}

/** "ngày 19 tháng 11 năm 2026", as written on a decision. */
export function longDate(iso: string): string {
  const p = parts(iso)
  return `ngày ${p.day} tháng ${p.month} năm ${p.year}`
}

/** A time typed without a zone ("2026-11-19 14:30:00"), read as +07:00. */
export function vietnamIso(local: string): string {
  return `${local.trim().replace(' ', 'T')}+07:00`
}

const NUMBER = new Intl.NumberFormat('vi-VN')

export function formatMoney(amount: number): string {
  return `${NUMBER.format(amount)} đ`
}

const SIZE = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 1 })

export function formatBytes(bytes: number): string {
  const units = ['B', 'KB', 'MB', 'GB']
  let value = bytes
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit += 1
  }
  return `${SIZE.format(value)} ${units[unit]}`
}

/** The time in +07:00 as a form shows it: "2026-11-20 03:15:00". */
export function vietnamWallClock(date: Date): string {
  const p = parts(date.toISOString())
  return `${p.year}-${p.month}-${p.day} ${p.hour}:${p.minute}:${p.second}`
}
