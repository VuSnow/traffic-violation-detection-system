// Plates are compared normalised: upper case, letters and digits only (design, Section 8.2).

const LENGTH_MESSAGE = 'Biển số cần từ 5 đến 12 chữ cái hoặc chữ số'

// Province (2 digits), series, then 4 or 5 digits. A car's series is 1 or 2 letters (30A, 51LD);
// a motorcycle's is a letter and a digit (29B1). The car form is tried first.
const CAR = /^(\d{2})([A-Z]{1,2})(\d{4,5})$/
const MOTORCYCLE = /^(\d{2})([A-Z]\d)(\d{4,5})$/

export function normalizePlate(text: string): string {
  return text.toUpperCase().replace(/[^A-Z0-9]/g, '')
}

/** Why a typed plate cannot be accepted, or null. The API applies the same rule. */
export function plateError(text: string): string | null {
  const plate = normalizePlate(text)
  if (plate.length === 0) return 'Nhập biển số'
  if (plate.length < 5 || plate.length > 12) return LENGTH_MESSAGE
  return null
}

export function isVietnamesePlate(text: string): boolean {
  const plate = normalizePlate(text)
  return CAR.test(plate) || MOTORCYCLE.test(plate)
}

/** The usual written form (30A-123.45), or the plate unchanged when it is not Vietnamese. */
export function formatPlate(text: string): string {
  const plate = normalizePlate(text)
  const match = CAR.exec(plate) ?? MOTORCYCLE.exec(plate)
  if (!match) return plate
  const [, province, series, number] = match
  const digits = number.length === 5 ? `${number.slice(0, 3)}.${number.slice(3)}` : number
  return `${province}${series}-${digits}`
}
