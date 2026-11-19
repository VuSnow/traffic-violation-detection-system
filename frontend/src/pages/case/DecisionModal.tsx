import { useMutation } from '@tanstack/react-query'
import { Alert, App, Descriptions, Form, InputNumber, Modal } from 'antd'
import { useNavigate } from 'react-router'
import { useApi } from '../../api/ApiContext'
import type { Case, FineRule, Owner, Vehicle } from '../../api/types'
import { errorMessage } from '../../lib/errors'
import { formatDateTime, formatMoney } from '../../lib/format'
import { VIOLATION_LABEL } from '../../lib/labels'
import { useRefreshCase } from './useCaseActions'

interface Props {
  open: boolean
  item: Case
  rule: FineRule
  owner: Owner
  vehicle: Vehicle
  onClose(): void
}

const dots = (value?: string | number) => (value === undefined || value === '' ? '' : String(value).replace(/\B(?=(\d{3})+(?!\d))/g, '.'))
const digits = (text?: string) => Number((text ?? '').replace(/\D/g, ''))

/** The decision form: the fine rule of the violation and vehicle, the amount within its range. */
export function DecisionModal({ open, item, rule, owner, vehicle, onClose }: Props) {
  const api = useApi()
  const navigate = useNavigate()
  const { message } = App.useApp()
  const refresh = useRefreshCase(item.id)
  const [form] = Form.useForm<{ amount: number }>()
  const range = `Số tiền phải từ ${formatMoney(rule.min_amount)} đến ${formatMoney(rule.max_amount)}`
  const issue = useMutation({
    mutationFn: (amount: number) => api.issueDecision(item.id, { amount }),
    onSuccess: (decision) => {
      message.success(`Đã ban hành quyết định ${decision.number}`)
      refresh()
      onClose()
      navigate(`/decisions/${decision.id}`)
    },
    onError: (error) => message.error(errorMessage(error)),
  })

  return (
    <Modal
      open={open}
      title="Lập quyết định xử phạt"
      okText="Ban hành quyết định"
      cancelText="Huỷ"
      okButtonProps={{ loading: issue.isPending }}
      onOk={() => form.submit()}
      onCancel={onClose}
      width={640}
      destroyOnHidden
    >
      <Descriptions column={1} size="small" bordered style={{ marginBottom: 16 }}>
        <Descriptions.Item label="Người vi phạm">{owner.full_name}</Descriptions.Item>
        <Descriptions.Item label="Phương tiện">
          {vehicle.plate_display} · {vehicle.brand} {vehicle.model}
        </Descriptions.Item>
        <Descriptions.Item label="Hành vi">
          {VIOLATION_LABEL[item.violation_type]}: {rule.description}
        </Descriptions.Item>
        <Descriptions.Item label="Thời điểm">{formatDateTime(item.trigger_at)}</Descriptions.Item>
        <Descriptions.Item label="Quy định tại">
          <span>{rule.provision}</span>
        </Descriptions.Item>
        <Descriptions.Item label="Khung tiền phạt">
          Từ {formatMoney(rule.min_amount)} đến {formatMoney(rule.max_amount)}
        </Descriptions.Item>
      </Descriptions>
      <Form form={form} layout="vertical" initialValues={{ amount: rule.default_amount }} onFinish={({ amount }) => issue.mutate(amount)} preserve={false}>
        <Form.Item
          label="Số tiền phạt (đồng)"
          name="amount"
          extra="Mặc định là mức trung bình của khung."
          rules={[
            {
              validator: (_, value?: number) =>
                value !== undefined && value !== null && value >= rule.min_amount && value <= rule.max_amount
                  ? Promise.resolve()
                  : Promise.reject(new Error(range)),
            },
          ]}
        >
          <InputNumber<number> style={{ width: '100%' }} formatter={dots} parser={digits} step={500_000} />
        </Form.Item>
      </Form>
      <Alert type="warning" showIcon title="Quyết định đã ban hành không thể sửa hoặc xoá." />
    </Modal>
  )
}
