import { Form, Input, Modal } from 'antd'

interface Props {
  open: boolean
  title: string
  okText: string
  description?: string
  loading: boolean
  onSubmit(reason: string): void
  onCancel(): void
}

/** Asks the reason of a rejection or a withdrawal: required, kept in the audit trail. */
export function ReasonModal({ open, title, okText, description, loading, onSubmit, onCancel }: Props) {
  const [form] = Form.useForm<{ reason: string }>()
  return (
    <Modal
      open={open}
      title={title}
      okText={okText}
      cancelText="Huỷ"
      okButtonProps={{ danger: true, loading }}
      onOk={() => form.submit()}
      onCancel={onCancel}
      destroyOnHidden
    >
      {description && <p>{description}</p>}
      <Form form={form} layout="vertical" onFinish={({ reason }) => onSubmit(reason.trim())} preserve={false}>
        <Form.Item label="Lý do" name="reason" rules={[{ required: true, whitespace: true, message: 'Nhập lý do' }]}>
          <Input.TextArea rows={3} maxLength={1000} showCount />
        </Form.Item>
      </Form>
    </Modal>
  )
}
