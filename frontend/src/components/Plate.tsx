import { formatPlate } from '../lib/plates'

/** A plate in its written form (30A-123.45), drawn like a plate. */
export function Plate({ value }: { value: string }) {
  return <span className="plate">{formatPlate(value)}</span>
}
