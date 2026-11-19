import { WarningOutlined } from '@ant-design/icons'
import { Table, Tooltip, Typography } from 'antd'
import type { TableProps } from 'antd'
import { Link, useNavigate } from 'react-router'
import type { CaseSummary } from '../api/types'
import { formatDateTime } from '../lib/format'
import { attentionMessages, VEHICLE_LABEL } from '../lib/labels'
import { Plate } from './Plate'
import { CaseStatusTag, ViolationTag } from './tags'

function PlateCell({ item }: { item: CaseSummary }) {
  if (item.plate) return <Plate value={item.plate} />
  if (item.ocr_text) {
    return (
      <Tooltip title={item.ocr_status === 'read' ? 'Biển số OCR đọc được, chờ xác nhận' : 'OCR chưa chắc chắn: chỉ là gợi ý'}>
        <span className={item.ocr_status === 'read' ? 'plate plate-ocr' : 'plate plate-guess'}>
          <Plate value={item.ocr_text} />
        </span>
      </Tooltip>
    )
  }
  return <Typography.Text type="secondary">Không đọc được</Typography.Text>
}

interface Props {
  items: CaseSummary[]
  loading?: boolean
  showCamera?: boolean
  pagination?: TableProps<CaseSummary>['pagination']
}

export function CasesTable({ items, loading, showCamera = true, pagination = false }: Props) {
  const navigate = useNavigate()
  const columns: TableProps<CaseSummary>['columns'] = [
    {
      key: 'thumbnail',
      width: 112,
      render: (_, item) =>
        item.thumbnail_url ? (
          <img className="case-thumb" src={item.thumbnail_url} alt="" />
        ) : (
          <div className="case-thumb case-thumb-empty">Đã xoá</div>
        ),
    },
    {
      title: 'Trường hợp',
      key: 'id',
      render: (_, item) => (
        <Link to={`/cases/${item.id}`} onClick={(event) => event.stopPropagation()}>
          Trường hợp #{item.id}
        </Link>
      ),
    },
    { title: 'Vi phạm', key: 'type', render: (_, item) => <ViolationTag type={item.violation_type} /> },
    {
      title: 'Phương tiện',
      key: 'vehicle',
      render: (_, item) => VEHICLE_LABEL[item.vehicle_class as keyof typeof VEHICLE_LABEL] ?? item.vehicle_class,
    },
    {
      title: showCamera ? 'Thời điểm · camera' : 'Thời điểm',
      key: 'trigger',
      render: (_, item) => (
        <div className="cell-stack">
          <span>{formatDateTime(item.trigger_at)}</span>
          {showCamera && <span className="muted small">{item.camera_name}</span>}
        </div>
      ),
    },
    { title: 'Biển số', key: 'plate', render: (_, item) => <PlateCell item={item} /> },
    { title: 'Trạng thái', key: 'status', render: (_, item) => <CaseStatusTag status={item.status} /> },
    {
      key: 'attention',
      width: 48,
      render: (_, item) =>
        item.needs_attention.length > 0 && item.status === 'pending' ? (
          <Tooltip title={attentionMessages(item.needs_attention).join('. ')}>
            <WarningOutlined className="attention-icon" aria-label="Cần chú ý" />
          </Tooltip>
        ) : null,
    },
  ]
  return (
    <Table<CaseSummary>
      rowKey="id"
      columns={columns}
      dataSource={items}
      loading={loading}
      pagination={pagination}
      onRow={(item) => ({ onClick: () => navigate(`/cases/${item.id}`), className: 'clickable-row' })}
      scroll={{ x: 'max-content' }}
      locale={{ emptyText: 'Không có trường hợp nào' }}
    />
  )
}
