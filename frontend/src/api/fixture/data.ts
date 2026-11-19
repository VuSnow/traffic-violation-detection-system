// The fixture's data: fictitious people and plates, the repository's camera ids, times relative to `now`.
// Nothing here comes from real footage or the real register.
import { vietnamDay } from '../../lib/format'
import { formatPlate } from '../../lib/plates'
import type {
  Account,
  Camera,
  Case,
  CaseEvent,
  Decision,
  EvidenceFrame,
  FineRule,
  Owner,
  Segment,
  Vehicle,
  ViolationType,
} from '../types'
import { frameImage, plateImage } from './images'
import { amountInWords } from './words'

export const DEMO_PASSWORD = 'demo'
export const DEMO_NOTICE = 'BẢN DEMO – KHÔNG CÓ GIÁ TRỊ PHÁP LÝ'
export const CLIP_URL = '/fixtures/clip.mp4'

export const LEGAL_BASES = [
  'Căn cứ Luật Xử lý vi phạm hành chính ngày 20 tháng 6 năm 2012; Luật sửa đổi, bổ sung một số điều của Luật Xử lý vi phạm hành chính ngày 13 tháng 11 năm 2020;',
  'Căn cứ Luật Trật tự, an toàn giao thông đường bộ ngày 27 tháng 6 năm 2024;',
  'Căn cứ Nghị định số 168/2024/NĐ-CP ngày 26 tháng 12 năm 2024 của Chính phủ quy định xử phạt vi phạm hành chính về trật tự, an toàn giao thông trong lĩnh vực giao thông đường bộ;',
]

export interface Store {
  accounts: Account[]
  cameras: Camera[]
  segments: Segment[]
  cases: Case[]
  events: (CaseEvent & { case_id: number })[]
  register: { vehicle: Vehicle; owner: Owner }[]
  fineRules: FineRule[]
  decisions: (Decision & { case_id: number })[]
}

const UNIT = 'Đội Cảnh sát giao thông số 1 – Công an Thành phố Demo'

const ACCOUNTS: Account[] = [
  { id: 1, username: 'truongphong', full_name: 'Nguyễn Văn An', title: 'Đội trưởng', unit: UNIT, role: 'authority' },
  { id: 2, username: 'canbo', full_name: 'Trần Thị Bình', title: 'Cán bộ', unit: UNIT, role: 'officer' },
]

const CAMERAS: Camera[] = [
  {
    camera_id: 'rlr_occasions-C',
    name: 'Camera C – Ngã tư Hoà Bình',
    location: 'Ngã tư Hoà Bình – Lê Lợi, phường Trung Tâm, Thành phố Demo',
    active: true,
    in_detection: true,
    rules: ['red_light'],
    motion: 'fixed',
    frame_size: [1280, 720],
  },
  {
    camera_id: 'traffic_video_modified',
    name: 'Camera nút giao Trần Phú',
    location: 'Nút giao Trần Phú – Nguyễn Trãi, phường Hải Châu Mới, Thành phố Demo',
    active: true,
    in_detection: true,
    rules: ['red_light'],
    motion: 'orb',
    frame_size: [1920, 1012],
  },
  {
    camera_id: 'video-test',
    name: 'Camera đường Võ Văn Kiệt',
    location: 'Đường Võ Văn Kiệt, đoạn qua cầu Số 3, Thành phố Demo',
    active: true,
    in_detection: true,
    rules: ['wrong_way'],
    motion: 'orb',
    frame_size: [1920, 1080],
  },
  {
    camera_id: 'quang-truong',
    name: 'Camera Quảng trường',
    location: 'Quảng trường Trung tâm, Thành phố Demo',
    active: false,
    in_detection: false,
    rules: [],
    motion: null,
    frame_size: null,
  },
]

const OWNERS: Owner[] = [
  { full_name: 'Lê Minh Tuấn', date_of_birth: '1985-03-12', id_number: '001085004321', address: 'Số 12 ngõ 45 phố Hoà Bình, phường Trung Tâm, Thành phố Demo', phone: '0912 345 678', email: 'le.minh.tuan@example.com' },
  { full_name: 'Phạm Thu Hà', date_of_birth: '1992-07-08', id_number: '001192007788', address: 'Số 8 đường Lê Lợi, phường Bến Thành Mới, Thành phố Demo', phone: '0987 654 321', email: 'pham.thu.ha@example.com' },
  { full_name: 'Hoàng Đức Long', date_of_birth: '1978-11-30', id_number: '001078001234', address: 'Số 230 đường Trần Phú, phường Hải Châu Mới, Thành phố Demo', phone: '0903 112 233', email: 'hoang.duc.long@example.com' },
  { full_name: 'Vũ Thị Mai', date_of_birth: '2000-01-15', id_number: '001300009876', address: 'Thôn Đông, xã An Hoà, Thành phố Demo', phone: '0868 777 999', email: 'vu.thi.mai@example.com' },
  { full_name: 'Đặng Quốc Bảo', date_of_birth: '1989-05-21', id_number: '001089005555', address: 'Số 77 đường Nguyễn Trãi, phường Thanh Xuân Mới, Thành phố Demo', phone: '0934 222 444', email: 'dang.quoc.bao@example.com' },
  { full_name: 'Bùi Thanh Hương', date_of_birth: '1995-09-02', id_number: '001195003030', address: 'Số 5 đường Võ Văn Kiệt, phường Cầu Số 3, Thành phố Demo', phone: '0977 135 246', email: 'bui.thanh.huong@example.com' },
]

function vehicle(plate: string, vehicle_type: Vehicle['vehicle_type'], brand: string, model: string, color: string): Vehicle {
  return { plate, plate_display: formatPlate(plate), vehicle_type, brand, model, color }
}

const REGISTER: { vehicle: Vehicle; owner: Owner }[] = [
  { vehicle: vehicle('30G88123', 'car', 'Toyota', 'Vios', 'Trắng'), owner: OWNERS[0] },
  { vehicle: vehicle('51H67890', 'car', 'Hyundai', 'Accent', 'Bạc'), owner: OWNERS[1] },
  { vehicle: vehicle('30G55501', 'car', 'Mazda', 'CX-5', 'Đỏ'), owner: OWNERS[2] },
  { vehicle: vehicle('29B188888', 'motorcycle', 'Honda', 'Wave Alpha', 'Đen'), owner: OWNERS[3] },
  { vehicle: vehicle('30H24680', 'truck', 'Hino', '300 Series', 'Xanh dương'), owner: OWNERS[4] },
  { vehicle: vehicle('51H23456', 'car', 'Kia', 'Morning', 'Vàng'), owner: OWNERS[5] },
  { vehicle: vehicle('29B177210', 'motorcycle', 'Yamaha', 'Exciter', 'Xanh'), owner: OWNERS[0] },
  { vehicle: vehicle('30G90011', 'car', 'VinFast', 'VF 5', 'Xám'), owner: OWNERS[2] },
]

const RED_LIGHT = 'Không chấp hành hiệu lệnh của đèn tín hiệu giao thông'
const WRONG_WAY = 'Đi ngược chiều của đường một chiều, đi ngược chiều trên đường có biển "Cấm đi ngược chiều"'

// Design, Section 6.5: starting values, to be checked by the team against the decree.
const FINE_RULES: FineRule[] = [
  { id: 1, violation_type: 'red_light', vehicle_category: 'car', provision: 'Điểm b khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP', description: RED_LIGHT, min_amount: 18_000_000, max_amount: 20_000_000, default_amount: 19_000_000 },
  { id: 2, violation_type: 'red_light', vehicle_category: 'motorcycle', provision: 'Điểm c khoản 7 Điều 7 Nghị định 168/2024/NĐ-CP', description: RED_LIGHT, min_amount: 4_000_000, max_amount: 6_000_000, default_amount: 5_000_000 },
  { id: 3, violation_type: 'wrong_way', vehicle_category: 'car', provision: 'Khoản 9 Điều 6 Nghị định 168/2024/NĐ-CP', description: WRONG_WAY, min_amount: 18_000_000, max_amount: 20_000_000, default_amount: 19_000_000 },
  { id: 4, violation_type: 'wrong_way', vehicle_category: 'motorcycle', provision: 'Khoản 7 Điều 7 Nghị định 168/2024/NĐ-CP', description: WRONG_WAY, min_amount: 4_000_000, max_amount: 6_000_000, default_amount: 5_000_000 },
]

const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

const WHY: Record<ViolationType, string> = {
  red_light: 'Crossed the stop line while the through signal was red.',
  wrong_way: 'Moved against the lane direction for 46 frames.',
}

function frameRoles(flags: string[]): EvidenceFrame['role'][] {
  if (flags.includes('entry_not_seen')) return ['first_seen', 'after']
  if (flags.includes('entry_estimated')) return ['before', 'estimated_entry', 'after']
  return ['before', 'entry', 'after']
}

interface CaseSeed {
  id: number
  segment: Segment
  violation_type: ViolationType
  vehicle_class: string
  offset_s: number
  ocr_status: Case['ocr_status']
  ocr_text: string | null
  ocr_agreement?: number | null
  flags?: string[]
  status?: Case['status']
  plate?: string | null
  plate_source?: Case['plate_source']
  notes?: string | null
  reject_reason?: string | null
  reviewed_after_h?: number
}

function makeCase(seed: CaseSeed, cameras: Camera[]): Case {
  const camera = cameras.find((c) => c.camera_id === seed.segment.camera_id)!
  const trigger = new Date(seed.segment.recorded_at).getTime() + seed.offset_s * 1000
  const flags = seed.flags ?? []
  const status = seed.status ?? 'pending'
  const deleted = status === 'rejected'
  const frames = deleted ? [] : frameRoles(flags).map((role) => ({ role, url: frameImage(role) }))
  const reviewed = status !== 'pending'
  const hidden = flags.includes('entry_not_seen') || flags.includes('entry_estimated')
  return {
    id: seed.id,
    segment_id: seed.segment.id,
    camera_id: camera.camera_id,
    camera_name: camera.name,
    violation_type: seed.violation_type,
    vehicle_class: seed.vehicle_class,
    trigger_at: new Date(trigger).toISOString(),
    status,
    plate: seed.plate ?? null,
    ocr_status: seed.ocr_status,
    ocr_text: seed.ocr_text,
    needs_attention: flags,
    thumbnail_url: deleted ? null : frameImage(hidden ? 'after' : 'entry'),
    event_id: `${seed.segment.id.toString(16).padStart(4, '0')}a7c3e91b:${seed.violation_type}:track-${String(seed.id * 7).padStart(4, '0')}`,
    start_at: new Date(trigger - 2500).toISOString(),
    end_at: new Date(trigger + 2500).toISOString(),
    why: WHY[seed.violation_type],
    signal_source: seed.violation_type === 'red_light' ? (flags.includes('simulated_signal') ? 'simulated_overlay' : 'camera') : null,
    ocr_agreement: seed.ocr_agreement ?? (seed.ocr_text ? 0.9 : null),
    plate_source: seed.plate_source ?? null,
    notes: seed.notes ?? null,
    reject_reason: seed.reject_reason ?? null,
    reviewer: reviewed ? { id: 1, full_name: ACCOUNTS[0].full_name } : null,
    reviewed_at: reviewed ? new Date(trigger + (seed.reviewed_after_h ?? 20) * HOUR).toISOString() : null,
    evidence: deleted
      ? { deleted: true, clip_url: null, frames: [], plate_url: null }
      : { deleted: false, clip_url: CLIP_URL, frames, plate_url: seed.ocr_text ? plateImage(seed.ocr_text) : null },
    decision: null,
  }
}

function segment(
  id: number,
  camera: Camera,
  recordedMsAgo: number,
  now: number,
  fields: Partial<Segment>,
): Segment {
  const recorded = now - recordedMsAgo
  const state = fields.state ?? 'done'
  return {
    id,
    camera_id: camera.camera_id,
    camera_name: camera.name,
    recorded_at: new Date(recorded).toISOString(),
    original_filename: `${camera.camera_id}.mp4`,
    size_bytes: 48_234_496,
    submitted_via: 'device',
    submitted_by: null,
    state,
    stage: null,
    progress: null,
    failure: null,
    case_count: 0,
    created_at: new Date(recorded + 6 * MINUTE).toISOString(),
    finished_at: state === 'done' || state === 'failed' ? new Date(recorded + 25 * MINUTE).toISOString() : null,
    ...fields,
  }
}

export function seed(now: Date): Store {
  const t = now.getTime()
  const [camC, camTranPhu, camVoVanKiet] = CAMERAS
  const authorityRef = { id: 1, full_name: ACCOUNTS[0].full_name }

  const s1 = segment(1, camC, 6 * DAY + 3 * HOUR, t, { case_count: 3, submitted_via: 'web', submitted_by: authorityRef, size_bytes: 6_481_920 })
  const s2 = segment(2, camTranPhu, 4 * DAY + 5 * HOUR, t, { case_count: 4, size_bytes: 52_428_800 })
  const s3 = segment(3, camVoVanKiet, 2 * DAY + 2 * HOUR, t, { case_count: 2, size_bytes: 31_457_280 })
  const s4 = segment(4, camC, 1 * DAY + 4 * HOUR, t, { case_count: 3, size_bytes: 6_481_920 })
  const s5 = segment(5, camVoVanKiet, 11 * DAY, t, { case_count: 2, size_bytes: 31_457_280 })
  const segments: Segment[] = [
    s5,
    s1,
    s2,
    s3,
    s4,
    segment(6, camC, 3 * HOUR, t, {
      state: 'failed',
      failure: 'The video is 1920x1080 but camera rlr_occasions-C expects 1280x720.',
      original_filename: 'cam-c-1080p.mp4',
      submitted_via: 'web',
      submitted_by: authorityRef,
    }),
    segment(7, camTranPhu, 40 * MINUTE, t, { state: 'processing', stage: 'tracking', progress: 0.42 }),
    segment(8, camVoVanKiet, 25 * MINUTE, t, { state: 'queued' }),
    segment(9, camC, 12 * MINUTE, t, { state: 'received' }),
  ]

  const cases: Case[] = [
    // s1: a fixed camera at night
    { id: 1, segment: s1, violation_type: 'red_light', vehicle_class: 'car', offset_s: 2, ocr_status: 'read', ocr_text: '30G88123', ocr_agreement: 0.94 },
    { id: 2, segment: s1, violation_type: 'red_light', vehicle_class: 'motorcycle', offset_s: 4, ocr_status: 'uncertain', ocr_text: '29B17721', ocr_agreement: 0.55, flags: ['plate_uncertain'] },
    { id: 3, segment: s1, violation_type: 'red_light', vehicle_class: 'motorcycle', offset_s: 6, ocr_status: 'read', ocr_text: '29B145678', status: 'rejected', reject_reason: 'Xe dừng trước vạch, hệ thống nhận nhầm.' },
    // s2: a moving camera with a simulated signal
    { id: 4, segment: s2, violation_type: 'red_light', vehicle_class: 'car', offset_s: 31, ocr_status: 'read', ocr_text: '51H23456', flags: ['simulated_signal'] },
    { id: 5, segment: s2, violation_type: 'red_light', vehicle_class: 'car', offset_s: 47, ocr_status: 'read', ocr_text: '51H67890', flags: ['simulated_signal'], status: 'approved', plate: '51H67890', plate_source: 'ocr' },
    { id: 6, segment: s2, violation_type: 'red_light', vehicle_class: 'motorcycle', offset_s: 63, ocr_status: 'uncertain', ocr_text: '59X31234', ocr_agreement: 0.48, flags: ['simulated_signal', 'plate_uncertain'], status: 'approved', plate: '59X312345', plate_source: 'reviewer', notes: 'Biển số đọc lại từ clip.' },
    { id: 7, segment: s2, violation_type: 'red_light', vehicle_class: 'car', offset_s: 88, ocr_status: 'read', ocr_text: '30G55501', flags: ['simulated_signal'], status: 'decided', plate: '30G55501', plate_source: 'ocr', reviewed_after_h: 2 },
    // s3: wrong way
    { id: 8, segment: s3, violation_type: 'wrong_way', vehicle_class: 'motorcycle', offset_s: 12, ocr_status: 'unreadable', ocr_text: null, flags: ['plate_unreadable'] },
    { id: 9, segment: s3, violation_type: 'wrong_way', vehicle_class: 'motorcycle', offset_s: 40, ocr_status: 'read', ocr_text: '29B188888', status: 'decided', plate: '29B188888', plate_source: 'ocr', reviewed_after_h: 3 },
    // s4: the fixed camera again
    { id: 10, segment: s4, violation_type: 'red_light', vehicle_class: 'bicycle', offset_s: 1, ocr_status: 'no_plate_found', ocr_text: null, flags: ['plate_not_found'] },
    { id: 11, segment: s4, violation_type: 'red_light', vehicle_class: 'car', offset_s: 3, ocr_status: 'read', ocr_text: '30H24680', status: 'approved', plate: '30H24680', plate_source: 'ocr', reviewed_after_h: 1 },
    { id: 12, segment: s4, violation_type: 'red_light', vehicle_class: 'car', offset_s: 5, ocr_status: 'read', ocr_text: '30G90011', flags: ['entry_estimated'] },
    // s5: older
    { id: 13, segment: s5, violation_type: 'wrong_way', vehicle_class: 'motorcycle', offset_s: 9, ocr_status: 'read', ocr_text: '29B166021', status: 'rejected', reject_reason: 'Xe quay đầu hợp lệ tại điểm mở dải phân cách.' },
    { id: 14, segment: s5, violation_type: 'wrong_way', vehicle_class: 'car', offset_s: 52, ocr_status: 'uncertain', ocr_text: '30E1172', flags: ['plate_uncertain'], status: 'rejected', reject_reason: 'Không đọc được biển số từ clip.' },
  ].map((c) => makeCase(c as CaseSeed, CAMERAS))

  const store: Store = {
    accounts: ACCOUNTS.map((a) => ({ ...a })),
    cameras: CAMERAS.map((c) => ({ ...c })),
    segments,
    cases,
    events: [],
    register: REGISTER,
    fineRules: FINE_RULES,
    decisions: [],
  }

  for (const c of cases) {
    if (c.status === 'pending') continue
    const at = c.reviewed_at!
    if (c.status === 'rejected') {
      store.events.push({ id: store.events.length + 1, case_id: c.id, kind: 'rejected', actor: authorityRef, data: { reason: c.reject_reason, from_status: 'pending' }, at })
      continue
    }
    store.events.push({ id: store.events.length + 1, case_id: c.id, kind: 'approved', actor: authorityRef, data: { plate: c.plate, plate_source: c.plate_source, notes: c.notes }, at })
  }
  store.events.push({ id: store.events.length + 1, case_id: 6, kind: 'plate_changed', actor: authorityRef, data: { before: '59X31234', after: '59X312345' }, at: new Date(new Date(cases[5].reviewed_at!).getTime() + 10 * MINUTE).toISOString() })

  for (const [caseId, amount] of [[7, 19_000_000], [9, 5_000_000]] as const) {
    const c = store.cases.find((x) => x.id === caseId)!
    const issuedAt = new Date(new Date(c.reviewed_at!).getTime() + HOUR).toISOString()
    const decision = buildDecision(store, c, store.accounts[0], amount, issuedAt)
    store.decisions.push(decision)
    c.decision = { id: decision.id, number: decision.number }
    store.events.push({ id: store.events.length + 1, case_id: c.id, kind: 'decision_issued', actor: authorityRef, data: { decision_id: decision.id, number: decision.number, amount }, at: issuedAt })
  }
  return store
}

export function vehicleCategory(type: string): FineRule['vehicle_category'] | null {
  if (type === 'motorcycle') return 'motorcycle'
  if (type === 'car' || type === 'bus' || type === 'truck') return 'car'
  return null
}

export function fineRuleFor(store: Store, violation: ViolationType, vehicleType: string): FineRule | null {
  const category = vehicleCategory(vehicleType)
  return store.fineRules.find((r) => r.violation_type === violation && r.vehicle_category === category) ?? null
}

export function buildDecision(store: Store, c: Case, issuer: Account, amount: number, issuedAt: string): Decision & { case_id: number } {
  const entry = store.register.find((r) => r.vehicle.plate === c.plate)!
  const rule = fineRuleFor(store, c.violation_type, entry.vehicle.vehicle_type)!
  const camera = store.cameras.find((x) => x.camera_id === c.camera_id)!
  // The sequence is counted per year, the year of the issue in +07:00.
  const year = vietnamDay(issuedAt).slice(0, 4)
  const sequence = store.decisions.filter((d) => vietnamDay(d.issued_at).slice(0, 4) === year).length + 1
  return {
    id: store.decisions.length + 1,
    case_id: c.id,
    number: `${sequence}/QĐ-XPHC`,
    issued_at: issuedAt,
    issuer: { full_name: issuer.full_name, title: issuer.title, unit: issuer.unit },
    owner: { ...entry.owner },
    vehicle: { ...entry.vehicle },
    violation: {
      case_id: c.id,
      event_id: c.event_id,
      violation_type: c.violation_type,
      description: rule.description,
      trigger_at: c.trigger_at,
      camera_id: camera.camera_id,
      camera_name: camera.name,
      location: camera.location,
      plate: c.plate!,
    },
    provision: rule.provision,
    amount,
    amount_in_words: amountInWords(amount),
    legal_bases: [...LEGAL_BASES],
    demo_notice: DEMO_NOTICE,
  }
}
