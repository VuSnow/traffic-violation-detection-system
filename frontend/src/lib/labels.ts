// The interface's Vietnamese words for the contract's values.
import type { CaseStatus, PlateStatus, Role, SegmentState, VehicleType, ViolationType } from '../api/types'

export const ROLE_LABEL: Record<Role, string> = {
  authority: 'Người có thẩm quyền',
  officer: 'Cán bộ',
}

export const CASE_STATUS_LABEL: Record<CaseStatus, string> = {
  pending: 'Chờ duyệt',
  approved: 'Đã xác nhận',
  rejected: 'Đã bác bỏ',
  decided: 'Đã ra quyết định',
}

export const CASE_STATUS_COLOR: Record<CaseStatus, string> = {
  pending: 'gold',
  approved: 'blue',
  rejected: 'default',
  decided: 'green',
}

export const SEGMENT_STATE_LABEL: Record<SegmentState, string> = {
  received: 'Đã nhận',
  queued: 'Chờ xử lý',
  processing: 'Đang xử lý',
  importing: 'Đang nhập kết quả',
  done: 'Hoàn tất',
  failed: 'Lỗi',
}

export const SEGMENT_STATE_COLOR: Record<SegmentState, string> = {
  received: 'default',
  queued: 'default',
  processing: 'processing',
  importing: 'processing',
  done: 'success',
  failed: 'error',
}

/** The detection service's stages while a segment is processed. */
export const STAGE_LABEL: Record<string, string> = {
  tracking: 'Theo vết phương tiện',
  'camera motion': 'Bù chuyển động camera',
  rules: 'Kiểm tra vi phạm',
  evidence: 'Cắt clip bằng chứng',
}

export const VIOLATION_LABEL: Record<ViolationType, string> = {
  red_light: 'Vượt đèn đỏ',
  wrong_way: 'Đi ngược chiều',
}

/** The detector's classes and the register's vehicle types. */
export const VEHICLE_LABEL: Record<VehicleType | 'bicycle', string> = {
  car: 'Ô tô',
  bus: 'Xe khách',
  truck: 'Xe tải',
  motorcycle: 'Xe máy',
  bicycle: 'Xe đạp',
}

export const PLATE_STATUS_LABEL: Record<PlateStatus, string> = {
  read: 'Đọc được',
  uncertain: 'Chưa chắc chắn',
  unreadable: 'Không đọc được',
  no_plate_found: 'Không tìm thấy biển số',
  not_attempted: 'Chưa đọc',
}

export const LOOKUP_WARNING_LABEL: Record<string, string> = {
  vehicle_type_mismatch: 'Loại xe trong đăng ký khác loại xe hệ thống phát hiện; mức phạt tính theo đăng ký.',
  no_fine_rule: 'Chưa có mức phạt cho vi phạm này với loại xe này.',
}

const NO_PLATE = 'Không có biển số đọc được'

// Design, Section 8.3.
const ATTENTION_LABEL: Record<string, string> = {
  simulated_signal: 'Đèn tín hiệu là hình mô phỏng trên video',
  entry_estimated: 'Thời điểm vượt vạch được ước lượng (xe bị che)',
  entry_not_seen: 'Không thấy lúc xe bắt đầu vượt vạch',
  plate_uncertain: 'Biển số chỉ là gợi ý, cần kiểm tra',
  plate_unreadable: NO_PLATE,
  plate_not_found: NO_PLATE,
  plate_not_attempted: NO_PLATE,
}

/** The reviewer's warnings for the service's flags, each message once. */
export function attentionMessages(flags: string[]): string[] {
  return [...new Set(flags.map((flag) => ATTENTION_LABEL[flag] ?? flag))]
}
