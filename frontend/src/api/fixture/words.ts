// An amount in Vietnamese words, as a decision writes it. The real API computes its own (Part 8); this one serves the fixture.

const DIGITS = ['không', 'một', 'hai', 'ba', 'bốn', 'năm', 'sáu', 'bảy', 'tám', 'chín']
const SCALES = ['', 'nghìn', 'triệu', 'tỷ']

// One group of three digits. `full` reads the hundreds even when zero, for a group after a larger one.
function groupWords(n: number, full: boolean): string[] {
  const hundreds = Math.floor(n / 100)
  const tens = Math.floor(n / 10) % 10
  const units = n % 10
  const words: string[] = []
  if (hundreds > 0 || full) words.push(DIGITS[hundreds], 'trăm')
  if (tens === 0) {
    if (units > 0 && (hundreds > 0 || full)) words.push('linh')
  } else if (tens === 1) {
    words.push('mười')
  } else {
    words.push(DIGITS[tens], 'mươi')
  }
  if (units === 1 && tens >= 2) words.push('mốt')
  else if (units === 5 && tens >= 1) words.push('lăm')
  else if (units > 0) words.push(DIGITS[units])
  return words
}

export function amountInWords(amount: number): string {
  const groups: number[] = []
  for (let n = amount; n > 0; n = Math.floor(n / 1000)) groups.push(n % 1000)
  const words: string[] = []
  for (let i = groups.length - 1; i >= 0; i -= 1) {
    if (groups[i] === 0) continue
    words.push(...groupWords(groups[i], i < groups.length - 1), SCALES[i])
  }
  const text = `${words.filter(Boolean).join(' ') || 'không'} đồng`
  return text[0].toUpperCase() + text.slice(1)
}
