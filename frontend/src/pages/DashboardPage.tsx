import { useQuery } from '@tanstack/react-query'
import { Card, Col, Row, Skeleton } from 'antd'
import { useApi } from '../api/ApiContext'
import type { CaseStatus } from '../api/types'
import { BarList } from '../components/BarList'
import { DailyColumns } from '../components/DailyColumns'
import { PageTitle } from '../components/PageTitle'
import { StatTile } from '../components/StatTile'
import { formatMoney } from '../lib/format'
import { CASE_STATUS_LABEL, VIOLATION_LABEL } from '../lib/labels'

const STATUSES: CaseStatus[] = ['pending', 'approved', 'rejected', 'decided']

export function DashboardPage() {
  const api = useApi()
  const stats = useQuery({
    queryKey: ['stats'],
    queryFn: () => api.stats(),
    refetchInterval: (query) => ((query.state.data?.segments_in_progress ?? 0) > 0 ? 5000 : false),
  })
  if (stats.isPending) return <Skeleton active />
  if (stats.isError) return <PageTitle title="Tổng quan">Không tải được số liệu.</PageTitle>
  const s = stats.data

  return (
    <>
      <PageTitle title="Tổng quan">Tình hình xử lý các trường hợp vi phạm do camera phát hiện.</PageTitle>
      <div className="stat-grid">
        {STATUSES.map((status) => (
          <StatTile key={status} label={CASE_STATUS_LABEL[status]} value={s.cases_by_status[status]} to={`/cases?status=${status}`} />
        ))}
        <StatTile label="Video đang xử lý" value={s.segments_in_progress} to="/segments" />
        {s.decisions && (
          <>
            <StatTile label="Quyết định đã ban hành" value={s.decisions.count} to="/decisions" />
            <StatTile label="Tổng tiền phạt" value={formatMoney(s.decisions.total_amount)} />
          </>
        )}
      </div>
      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} xl={15}>
          <Card title="Số trường hợp theo ngày" extra={<span className="muted">14 ngày gần nhất</span>}>
            <DailyColumns days={s.cases_per_day} />
          </Card>
        </Col>
        <Col xs={24} xl={9}>
          <Card title="Phân bố trường hợp">
            <BarList
              label="Theo loại vi phạm"
              items={(Object.keys(VIOLATION_LABEL) as (keyof typeof VIOLATION_LABEL)[]).map((type) => ({
                key: type,
                label: VIOLATION_LABEL[type],
                value: s.cases_by_type[type],
              }))}
            />
            <BarList
              label="Theo camera"
              items={s.cases_by_camera.map((c) => ({ key: c.camera_id, label: c.camera_name, value: c.count }))}
            />
          </Card>
        </Col>
      </Row>
    </>
  )
}
