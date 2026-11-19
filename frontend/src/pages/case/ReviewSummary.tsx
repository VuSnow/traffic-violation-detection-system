import { EditOutlined, RollbackOutlined } from '@ant-design/icons'
import { Button, Descriptions, Flex } from 'antd'
import { useState } from 'react'
import { Link } from 'react-router'
import type { Case } from '../../api/types'
import { Plate } from '../../components/Plate'
import { CaseStatusTag } from '../../components/tags'
import { formatDateTime } from '../../lib/format'
import { PlateModal } from './PlateModal'
import { ReasonModal } from './ReasonModal'
import { useCaseActions } from './useCaseActions'

/** A reviewed case: what was decided, by whom; for the authority, the acts still open on an approved case. */
export function ReviewSummary({ item, canAct }: { item: Case; canAct: boolean }) {
  const { reject, correctPlate } = useCaseActions(item.id)
  const [editing, setEditing] = useState(false)
  const [withdrawing, setWithdrawing] = useState(false)
  const open = canAct && item.status === 'approved'

  return (
    <>
      <Descriptions column={1} size="small">
        <Descriptions.Item label="Trạng thái">
          <CaseStatusTag status={item.status} />
        </Descriptions.Item>
        {item.plate && (
          <Descriptions.Item label="Biển số xác nhận">
            <Flex gap={8} align="center" wrap>
              <Plate value={item.plate} />
              <span className="muted">{item.plate_source === 'ocr' ? 'theo OCR' : 'người duyệt nhập'}</span>
            </Flex>
          </Descriptions.Item>
        )}
        {item.reviewer && <Descriptions.Item label="Người duyệt">{item.reviewer.full_name}</Descriptions.Item>}
        {item.reviewed_at && <Descriptions.Item label="Thời điểm duyệt">{formatDateTime(item.reviewed_at)}</Descriptions.Item>}
        {item.notes && <Descriptions.Item label="Ghi chú">{item.notes}</Descriptions.Item>}
        {item.reject_reason && <Descriptions.Item label="Lý do bác bỏ">{item.reject_reason}</Descriptions.Item>}
        {item.decision && (
          <Descriptions.Item label="Quyết định">
            <Link to={`/decisions/${item.decision.id}`}>{item.decision.number}</Link>
          </Descriptions.Item>
        )}
      </Descriptions>
      {open && (
        <Flex gap={8} justify="flex-end" wrap style={{ marginTop: 12 }}>
          <Button icon={<EditOutlined />} onClick={() => setEditing(true)}>
            Sửa biển số
          </Button>
          <Button danger icon={<RollbackOutlined />} onClick={() => setWithdrawing(true)}>
            Thu hồi xác nhận
          </Button>
        </Flex>
      )}
      <PlateModal
        open={editing}
        current={item.plate ?? ''}
        loading={correctPlate.isPending}
        onSubmit={(plate) => correctPlate.mutate(plate, { onSuccess: () => setEditing(false) })}
        onCancel={() => setEditing(false)}
      />
      <ReasonModal
        open={withdrawing}
        title={`Thu hồi xác nhận trường hợp #${item.id}`}
        okText="Thu hồi"
        description="Dùng khi đã xác nhận nhầm, hoặc không tìm được chủ phương tiện. Trường hợp chuyển sang bị bác bỏ và bằng chứng bị xoá."
        loading={reject.isPending}
        onSubmit={(reason) => reject.mutate(reason, { onSuccess: () => setWithdrawing(false) })}
        onCancel={() => setWithdrawing(false)}
      />
    </>
  )
}
