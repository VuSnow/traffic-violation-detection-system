import { ApiError } from '../api/ReviewApi'

// The API's details are English sentences for developers; the interface says what happened by status.
const BY_STATUS: Record<number, string> = {
  401: 'Phiên đăng nhập đã hết hạn, hãy đăng nhập lại',
  403: 'Bạn không có quyền làm việc này',
  404: 'Không tìm thấy dữ liệu',
  409: 'Trường hợp đã được xử lý ở nơi khác; dữ liệu đã được tải lại',
  413: 'Tệp quá lớn (tối đa 4096 MB)',
  422: 'Giá trị không hợp lệ',
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return BY_STATUS[error.status] ?? 'Máy chủ gặp lỗi, hãy thử lại'
  return 'Không kết nối được máy chủ, hãy thử lại'
}
