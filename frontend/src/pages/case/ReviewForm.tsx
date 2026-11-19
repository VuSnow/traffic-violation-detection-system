import { Alert, Button, Flex, Form, Input, Typography } from 'antd'
import { useState } from 'react'
import type { Case } from '../../api/types'
import { Plate } from '../../components/Plate'
import { PlateHints } from './PlateHints'
import { plateRule } from './plateRules'
import { ReasonModal } from './ReasonModal'
import { useCaseActions } from './useCaseActions'

interface Fields {
  plate: string
  notes?: string
}

/** The authority's review of a pending case: confirm the violation with its plate, or reject it. */
export function ReviewForm({ item }: { item: Case }) {
  const { approve, reject } = useCaseActions(item.id)
  const [form] = Form.useForm<Fields>()
  const plate = Form.useWatch('plate', form)
  const [rejecting, setRejecting] = useState(false)
  const bicycle = item.vehicle_class === 'bicycle'
  // Only a plate the OCR is sure of is prefilled; an uncertain one is offered, never assumed.
  const prefill = item.ocr_status === 'read' && item.ocr_text ? item.ocr_text : ''
  const suggestion = item.ocr_status === 'uncertain' ? item.ocr_text : null

  return (
    <>
      {bicycle && <Alert type="info" showIcon title="Xe đạp không có biển số nên chỉ có thể bác bỏ." style={{ marginBottom: 16 }} />}
      <Form<Fields>
        form={form}
        layout="vertical"
        initialValues={{ plate: prefill, notes: '' }}
        onFinish={(fields) => approve.mutate({ plate: fields.plate, notes: fields.notes?.trim() || null })}
        disabled={approve.isPending}
      >
        <Form.Item
          label="Biển số xác nhận"
          name="plate"
          rules={bicycle ? [] : [plateRule]}
          extra={<PlateHints value={plate} />}
        >
          <Input className="plate-input" maxLength={20} disabled={bicycle} placeholder="Đọc biển số trên clip và ảnh" />
        </Form.Item>
        {suggestion && (
          <Flex align="center" gap={8} wrap style={{ marginTop: -8, marginBottom: 16 }}>
            <Typography.Text type="secondary">Gợi ý từ OCR (chưa chắc chắn):</Typography.Text>
            <Plate value={suggestion} />
            <Button size="small" onClick={() => form.setFieldValue('plate', suggestion)}>
              Dùng gợi ý
            </Button>
          </Flex>
        )}
        <Form.Item label="Ghi chú" name="notes">
          <Input.TextArea rows={2} maxLength={1000} placeholder="Không bắt buộc" disabled={bicycle} />
        </Form.Item>
        <Flex gap={8} justify="flex-end">
          <Button danger onClick={() => setRejecting(true)}>
            Bác bỏ
          </Button>
          <Button type="primary" htmlType="submit" loading={approve.isPending} disabled={bicycle}>
            Xác nhận
          </Button>
        </Flex>
      </Form>
      <ReasonModal
        open={rejecting}
        title={`Bác bỏ trường hợp #${item.id}`}
        okText="Bác bỏ trường hợp"
        description="Phương tiện được xem là không vi phạm. Clip và ảnh bằng chứng sẽ bị xoá; trường hợp và lý do vẫn được lưu."
        loading={reject.isPending}
        onSubmit={(reason) => reject.mutate(reason, { onSuccess: () => setRejecting(false) })}
        onCancel={() => setRejecting(false)}
      />
    </>
  )
}
