// Drawn placeholders for the evidence images: the static interface carries no real footage.
import { formatPlate } from '../../lib/plates'
import type { EvidenceFrame } from '../types'

const ROLE_TEXT: Record<EvidenceFrame['role'], string> = {
  before: 'Trước vi phạm',
  entry: 'Lúc vi phạm',
  after: 'Sau vi phạm',
  estimated_entry: 'Lúc vi phạm (ước lượng)',
  first_seen: 'Lần đầu thấy xe',
}

// Where the vehicle is drawn, from the bottom of the image towards the stop line and past it.
const VEHICLE_Y: Record<EvidenceFrame['role'], number> = {
  first_seen: 292,
  before: 272,
  entry: 222,
  estimated_entry: 222,
  after: 150,
}

function dataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

export function frameImage(role: EvidenceFrame['role']): string {
  const y = VEHICLE_Y[role]
  return dataUrl(`<svg xmlns="http://www.w3.org/2000/svg" width="640" height="360" viewBox="0 0 640 360">
<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1e293b"/><stop offset="1" stop-color="#475569"/></linearGradient></defs>
<rect width="640" height="360" fill="url(#sky)"/>
<polygon points="250,90 390,90 600,360 40,360" fill="#334155"/>
<line x1="320" y1="90" x2="320" y2="360" stroke="#e2e8f0" stroke-width="3" stroke-dasharray="16 14"/>
<line x1="120" y1="246" x2="520" y2="246" stroke="#f8fafc" stroke-width="6"/>
<rect x="560" y="40" width="40" height="96" rx="8" fill="#0f172a"/>
<circle cx="580" cy="64" r="12" fill="#ef4444"/><circle cx="580" cy="112" r="12" fill="#1e3a2a"/>
<rect x="${352 - (y - 90) / 6}" y="${y}" width="${60 + (y - 90) / 4}" height="${34 + (y - 90) / 8}" rx="6" fill="#e2e8f0" stroke="#f59e0b" stroke-width="3"/>
<rect x="0" y="0" width="640" height="40" fill="#0f172a" fill-opacity="0.7"/>
<text x="16" y="27" fill="#f8fafc" font-family="sans-serif" font-size="18">Ảnh minh hoạ · ${ROLE_TEXT[role]}</text>
</svg>`)
}

export function plateImage(plate: string): string {
  return dataUrl(`<svg xmlns="http://www.w3.org/2000/svg" width="320" height="96" viewBox="0 0 320 96">
<rect x="3" y="3" width="314" height="90" rx="10" fill="#f8fafc" stroke="#111827" stroke-width="5"/>
<text x="160" y="64" text-anchor="middle" fill="#111827" font-family="monospace" font-weight="bold" font-size="40">${formatPlate(plate)}</text>
</svg>`)
}
