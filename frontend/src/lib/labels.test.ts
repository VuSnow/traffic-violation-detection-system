import { describe, expect, it } from 'vitest'
import { attentionMessages } from './labels'

describe('attentionMessages', () => {
  it('gives the Vietnamese label of each flag', () => {
    expect(attentionMessages(['simulated_signal', 'plate_uncertain'])).toEqual([
      'Đèn tín hiệu là hình mô phỏng trên video',
      'Biển số chỉ là gợi ý, cần kiểm tra',
    ])
  })

  it('shows the three flags of a missing plate once', () => {
    expect(attentionMessages(['plate_unreadable', 'plate_not_found'])).toEqual(['Không có biển số đọc được'])
  })

  it('shows a flag it does not know as it is', () => {
    expect(attentionMessages(['new_flag'])).toEqual(['new_flag'])
  })
})
