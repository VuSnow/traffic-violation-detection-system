import { useQuery } from '@tanstack/react-query'
import { Alert, Card, Col, Descriptions, Result, Row, Spin } from 'antd'
import { useParams } from 'react-router'
import { useApi } from '../api/ApiContext'
import { CasesTable } from '../components/CasesTable'
import { PageTitle } from '../components/PageTitle'
import { SegmentState } from '../components/tags'
import { formatBytes, formatDateTime } from '../lib/format'
import { IN_PROGRESS, REFRESH_MS, sourceText } from './SegmentsPage'

export function SegmentDetailPage() {
  const api = useApi()
  const id = Number(useParams().segmentId)
  const segment = useQuery({
    queryKey: ['segment', id],
    queryFn: () => api.segment(id),
    refetchInterval: (query) => (query.state.data && IN_PROGRESS.includes(query.state.data.state) ? REFRESH_MS : false),
  })
  if (segment.isPending) return <Spin />
  if (segment.isError) return <Result status="404" title="Không tìm thấy video" />
  const s = segment.data

  return (
    <>
      <PageTitle title={`Video #${s.id}`}>{s.camera_name}</PageTitle>
      {s.failure && <Alert type="error" showIcon title="Không xử lý được video này" description={s.failure} style={{ marginBottom: 16 }} />}
      <Row gutter={[16, 16]}>
        <Col xs={24} xl={14}>
          <Card title="Video gốc">
            <video className="evidence-video" src={api.segmentVideoUrl(s.id)} controls preload="metadata" />
          </Card>
        </Col>
        <Col xs={24} xl={10}>
          <Card title="Thông tin">
            <Descriptions column={1} size="small">
              <Descriptions.Item label="Camera">{s.camera_name}</Descriptions.Item>
              <Descriptions.Item label="Ghi lúc">{formatDateTime(s.recorded_at)}</Descriptions.Item>
              <Descriptions.Item label="Tệp">
                {s.original_filename} ({formatBytes(s.size_bytes)})
              </Descriptions.Item>
              <Descriptions.Item label="Nguồn">{sourceText(s)}</Descriptions.Item>
              <Descriptions.Item label="Trạng thái">
                <SegmentState segment={s} />
              </Descriptions.Item>
              <Descriptions.Item label="Nhận lúc">{formatDateTime(s.created_at)}</Descriptions.Item>
              {s.finished_at && <Descriptions.Item label="Xong lúc">{formatDateTime(s.finished_at)}</Descriptions.Item>}
            </Descriptions>
          </Card>
        </Col>
        <Col span={24}>
          <Card title={`Trường hợp vi phạm (${s.cases.length})`}>
            <CasesTable items={s.cases} showCamera={false} />
          </Card>
        </Col>
      </Row>
    </>
  )
}
