import { useQuery } from '@tanstack/react-query'
import { Empty, Timeline, Typography } from 'antd'
import { useApi } from '../../api/ApiContext'
import type { CaseEvent } from '../../api/types'
import { formatDateTime, formatMoney } from '../../lib/format'
import { formatPlate } from '../../lib/plates'

function describe(event: CaseEvent): string {
  const data = event.data as Record<string, string | number | null>
  switch (event.kind) {
    case 'approved':
      return `Xác nhận vi phạm, biển số ${formatPlate(String(data.plate))}`
    case 'rejected':
      return data.from_status === 'approved' ? `Thu hồi xác nhận: ${data.reason}` : `Bác bỏ: ${data.reason}`
    case 'plate_changed':
      return `Sửa biển số ${formatPlate(String(data.before))} → ${formatPlate(String(data.after))}`
    case 'decision_issued':
      // An officer's history has no number nor amount (the API keeps decisions for the authority).
      return data.number ? `Ban hành quyết định ${data.number} · ${formatMoney(Number(data.amount))}` : 'Ban hành quyết định'
  }
}

const COLOR: Record<CaseEvent['kind'], string> = { approved: 'blue', rejected: 'gray', plate_changed: 'orange', decision_issued: 'green' }

/** The case's audit trail, oldest first. */
export function CaseHistory({ caseId }: { caseId: number }) {
  const api = useApi()
  const events = useQuery({ queryKey: ['case-events', caseId], queryFn: () => api.caseEvents(caseId) })
  if (!events.data?.length) return <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Chưa có thao tác nào" />
  return (
    <Timeline
      items={events.data.map((event) => ({
        key: event.id,
        color: COLOR[event.kind],
        content: (
          <>
            <div>{describe(event)}</div>
            <Typography.Text type="secondary" className="small">
              {event.actor.full_name} · {formatDateTime(event.at)}
            </Typography.Text>
          </>
        ),
      }))}
    />
  )
}
