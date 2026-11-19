import { describe, expect, it } from 'vitest'
import { formatPlate, isVietnamesePlate, normalizePlate, plateError } from './plates'

describe('normalizePlate', () => {
  it('upper-cases and keeps only letters and digits', () => {
    expect(normalizePlate(' 30a-123.45 ')).toBe('30A12345')
  })
})

describe('plateError', () => {
  it('accepts 5 to 12 letters or digits after normalising', () => {
    expect(plateError('30a-123.45')).toBeNull()
    expect(plateError('AB123')).toBeNull()
    expect(plateError('ABCDEF123456')).toBeNull()
  })

  it('asks for a plate when there is none', () => {
    expect(plateError(' -. ')).toBe('Nhập biển số')
  })

  it('refuses fewer than 5 or more than 12 characters', () => {
    expect(plateError('30-A.1')).toBe('Biển số cần từ 5 đến 12 chữ cái hoặc chữ số')
    expect(plateError('30A1234567890')).toBe('Biển số cần từ 5 đến 12 chữ cái hoặc chữ số')
  })
})

describe('isVietnamesePlate', () => {
  it.each(['30A12345', '30A1234', '51LD12345', '29B112345', '59X31234', '30a-123.45'])('accepts %s', (plate) => {
    expect(isVietnamesePlate(plate)).toBe(true)
  })

  it.each(['AB123', '1234567', 'ABC1234567', '3A12345'])('refuses %s', (plate) => {
    expect(isVietnamesePlate(plate)).toBe(false)
  })
})

describe('formatPlate', () => {
  it.each([
    ['30A12345', '30A-123.45'],
    ['30A1234', '30A-1234'],
    ['51LD12345', '51LD-123.45'],
    ['29B112345', '29B1-123.45'],
    ['59X31234', '59X-312.34'],
  ])('shows %s as %s', (plate, shown) => {
    expect(formatPlate(plate)).toBe(shown)
  })

  it('leaves a plate of another country as it is', () => {
    expect(formatPlate('AB123')).toBe('AB123')
  })
})
