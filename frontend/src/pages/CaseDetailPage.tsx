import { useQuery } from '@tanstack/react-query'
import { Card, Col, Flex, Result, Row, Skeleton } from 'antd'
import { Link, useParams } from 'react-router'
import { useApi } from '../api/ApiContext'
import { useUser } from '../auth/AuthContext'
import { PageTitle } from '../components/PageTitle'
import { CaseStatusTag, ViolationTag } from '../components/tags'
import { formatDateTime } from '../lib/format'
import { VEHICLE_LABEL } from '../lib/labels'
import { CaseHistory } from './case/CaseHistory'
import { EvidencePanel } from './case/EvidencePanel'
import { OwnerPanel } from './case/OwnerPanel'
import { PlatePanel } from './case/PlatePanel'
import { ReviewForm } from './case/ReviewForm'
import { ReviewSummary } from './case/ReviewSummary'

export function CaseDetailPage() {
  const api = useApi()
  const user = useUser()
  const id = Number(useParams().caseId)
  const query = useQuery({ queryKey: ['case', id], queryFn: () => api.getCase(id) })
  if (query.isPending) return <Skeleton active />
  if (query.isError) return <Result status="404" title="Không tìm thấy trường hợp này" />
  const item = query.data
  const authority = user.role === 'authority'
  const reviewed = item.status === 'approved' || item.status === 'decided'

  return (
    <>
      <PageTitle
        title={`Trường hợp #${item.id}`}
        extra={
          <Flex gap={4}>
            <ViolationTag type={item.violation_type} />
            <CaseStatusTag status={item.status} />
          </Flex>
        }
      >
        {item.camera_name} · {formatDateTime(item.trigger_at)} ·{' '}
        {VEHICLE_LABEL[item.vehicle_class as keyof typeof VEHICLE_LABEL] ?? item.vehicle_class} ·{' '}
        <Link to={`/segments/${item.segment_id}`}>Video #{item.segment_id}</Link>
      </PageTitle>
      <Row gutter={[16, 16]}>
        <Col xs={24} xl={15}>
          <EvidencePanel item={item} />
        </Col>
        <Col xs={24} xl={9}>
          <Flex vertical gap={16}>
            <Card title="Biển số">
              <PlatePanel item={item} />
            </Card>
            <Card title={item.status === 'pending' ? 'Duyệt trường hợp' : 'Kết quả duyệt'}>
              {item.status === 'pending' && authority ? (
                <ReviewForm item={item} />
              ) : item.status === 'pending' ? (
                <span className="muted">Đang chờ người có thẩm quyền duyệt.</span>
              ) : (
                <ReviewSummary item={item} canAct={authority} />
              )}
            </Card>
            {authority && reviewed && (
              <Card title="Tra cứu chủ phương tiện">
                <OwnerPanel item={item} />
              </Card>
            )}
            <Card title="Lịch sử xử lý">
              <CaseHistory caseId={item.id} />
            </Card>
          </Flex>
        </Col>
      </Row>
    </>
  )
}
