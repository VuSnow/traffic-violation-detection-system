import { describe, expect, it } from 'vitest'
import { amountInWords } from './words'

describe('amountInWords', () => {
  it.each([
    [19_000_000, 'Mười chín triệu đồng'],
    [4_500_000, 'Bốn triệu năm trăm nghìn đồng'],
    [18_250_000, 'Mười tám triệu hai trăm năm mươi nghìn đồng'],
    [5_105_000, 'Năm triệu một trăm linh năm nghìn đồng'],
    [20_000_000, 'Hai mươi triệu đồng'],
    [21_000_000, 'Hai mươi mốt triệu đồng'],
    [15_000_000, 'Mười lăm triệu đồng'],
  ])('writes %i as %s', (amount, words) => {
    expect(amountInWords(amount)).toBe(words)
  })
})
