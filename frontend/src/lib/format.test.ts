import { describe, expect, it } from 'vitest'
import { formatBytes, formatDate, formatDateTime, formatMoney, longDate, vietnamDay, vietnamIso, vietnamWallClock } from './format'

describe('dates, always in +07:00 whatever the browser zone', () => {
  it('shows a date and time', () => {
    expect(formatDateTime('2026-11-19T07:30:05Z')).toBe('19/11/2026 14:30:05')
  })

  it('shows the day of a time late in the UTC evening as the next day', () => {
    expect(formatDate('2026-11-19T20:00:00Z')).toBe('20/11/2026')
    expect(vietnamDay('2026-11-19T20:00:00Z')).toBe('2026-11-20')
  })

  it('writes the date of a decision in words', () => {
    expect(longDate('2026-11-19T07:30:05Z')).toBe('ngày 19 tháng 11 năm 2026')
  })

  it('reads a time typed without a zone as +07:00', () => {
    expect(vietnamIso('2026-11-19 14:30:00')).toBe('2026-11-19T14:30:00+07:00')
  })
})

describe('numbers', () => {
  it('shows an amount in dong with dots between thousands', () => {
    expect(formatMoney(19000000)).toBe('19.000.000 đ')
  })

  it('shows a file size', () => {
    expect(formatBytes(734003200)).toBe('700 MB')
    expect(formatBytes(1536)).toBe('1,5 KB')
    expect(formatBytes(512)).toBe('512 B')
  })
})

describe('vietnamWallClock', () => {
  it('gives the time in +07:00 as typed in a form', () => {
    expect(vietnamWallClock(new Date('2026-11-19T20:15:00Z'))).toBe('2026-11-20 03:15:00')
  })
})
