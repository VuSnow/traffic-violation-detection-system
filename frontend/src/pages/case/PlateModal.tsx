import { Form, Input, Modal } from 'antd'
import { PlateHints } from './PlateHints'
import { plateRule } from './plateRules'

interface Props {
  open: boolean
  current: string
  loading: boolean
  onSubmit(plate: string): void
  onCancel(): void
}

export function PlateModal({ open, current, loading, onSubmit, onCancel }: Props) {
  const [form] = Form.useForm<{ plate: string }>()
  const value = Form.useWatch('plate', form)
  return (
    <Modal
      open={open}
      title="Sửa biển số"
      okText="Lưu và tra cứu lại"
      cancelText="Huỷ"
      okButtonProps={{ loading }}
      onOk={() => form.submit()}
      onCancel={onCancel}
      destroyOnHidden
    >
      <p>Việc sửa biển số được ghi vào lịch sử xử lý. Hệ thống tra cứu lại chủ phương tiện theo biển số mới.</p>
      <Form form={form} layout="vertical" initialValues={{ plate: current }} onFinish={({ plate }) => onSubmit(plate)} preserve={false}>
        <Form.Item label="Biển số mới" name="plate" rules={[plateRule]} extra={<PlateHints value={value} />}>
          <Input className="plate-input" maxLength={20} />
        </Form.Item>
      </Form>
    </Modal>
  )
}
