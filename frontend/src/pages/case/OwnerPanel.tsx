import { FileDoneOutlined } from '@ant-design/icons'
import { useQuery } from '@tanstack/react-query'
import { Alert, Button, Descriptions, Divider, Skeleton, Space, Typography } from 'antd'
import { useState } from 'react'
import { useApi } from '../../api/ApiContext'
import type { Case } from '../../api/types'
import { Plate } from '../../components/Plate'
import { formatDate, formatMoney } from '../../lib/format'
import { LOOKUP_WARNING_LABEL, VEHICLE_LABEL } from '../../lib/labels'
import { DecisionModal } from './DecisionModal'

/** The register's answer for the confirmed plate (authority only), and the way to the decision. */
export function OwnerPanel({ item }: { item: Case }) {
  const api = useApi()
  const [deciding, setDeciding] = useState(false)
  const lookup = useQuery({ queryKey: ['owner', item.id, item.plate], queryFn: () => api.owner(item.id) })
  if (lookup.isPending) return <Skeleton active />
  if (lookup.isError) return <Alert type="error" title="Không tra cứu được cơ sở dữ liệu đăng ký xe" />
  const result = lookup.data

  if (!result.found || !result.owner || !result.vehicle) {
    return (
      <Alert
        type="warning"
        showIcon
        title="Không tìm thấy chủ phương tiện"
        description={
          <>
            Không có biển số <Plate value={result.plate} /> trong cơ sở dữ liệu đăng ký. Kiểm tra lại biển số trên clip và sửa nếu cần;
            nếu vẫn không có, thu hồi xác nhận. Chưa thể lập quyết định.
          </>
        }
      />
    )
  }

  const { owner, vehicle, fine_rule: rule } = result
  return (
    <>
      {result.warnings.map((warning) => (
        <Alert key={warning} type="warning" showIcon title={LOOKUP_WARNING_LABEL[warning] ?? warning} style={{ marginBottom: 12 }} />
      ))}
      <Descriptions column={1} size="small" title="Chủ phương tiện">
        <Descriptions.Item label="Họ và tên">{owner.full_name}</Descriptions.Item>
        <Descriptions.Item label="Ngày sinh">{formatDate(owner.date_of_birth)}</Descriptions.Item>
        <Descriptions.Item label="Số định danh">{owner.id_number}</Descriptions.Item>
        <Descriptions.Item label="Địa chỉ">{owner.address}</Descriptions.Item>
        <Descriptions.Item label="Điện thoại">{owner.phone}</Descriptions.Item>
        <Descriptions.Item label="Email">{owner.email}</Descriptions.Item>
      </Descriptions>
      <Divider style={{ margin: '12px 0' }} />
      <Descriptions column={1} size="small" title="Phương tiện">
        <Descriptions.Item label="Biển số">{vehicle.plate_display}</Descriptions.Item>
        <Descriptions.Item label="Loại xe">{VEHICLE_LABEL[vehicle.vehicle_type]}</Descriptions.Item>
        <Descriptions.Item label="Nhãn hiệu">{`${vehicle.brand} ${vehicle.model}`}</Descriptions.Item>
        <Descriptions.Item label="Màu sơn">{vehicle.color}</Descriptions.Item>
      </Descriptions>
      {rule && item.status === 'approved' && (
        <>
          <Divider style={{ margin: '12px 0' }} />
          <Space orientation="vertical" size={8} style={{ width: '100%' }}>
            <Typography.Text type="secondary">
              Khung phạt: {formatMoney(rule.min_amount)} – {formatMoney(rule.max_amount)} ({rule.provision})
            </Typography.Text>
            <Button type="primary" block icon={<FileDoneOutlined />} onClick={() => setDeciding(true)}>
              Lập quyết định xử phạt
            </Button>
          </Space>
          <DecisionModal open={deciding} item={item} rule={rule} owner={owner} vehicle={vehicle} onClose={() => setDeciding(false)} />
        </>
      )}
    </>
  )
}
