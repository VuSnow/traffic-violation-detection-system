import { Progress, Tag, Typography } from 'antd'
import type { CaseStatus, Segment, ViolationType } from '../api/types'
import {
  CASE_STATUS_COLOR,
  CASE_STATUS_LABEL,
  SEGMENT_STATE_COLOR,
  SEGMENT_STATE_LABEL,
  STAGE_LABEL,
  VIOLATION_LABEL,
} from '../lib/labels'

export function CaseStatusTag({ status }: { status: CaseStatus }) {
  return <Tag color={CASE_STATUS_COLOR[status]}>{CASE_STATUS_LABEL[status]}</Tag>
}

export function ViolationTag({ type }: { type: ViolationType }) {
  return <Tag color={type === 'red_light' ? 'red' : 'orange'}>{VIOLATION_LABEL[type]}</Tag>
}

/** "Theo vết phương tiện · 42%" while the detection service works on a segment. */
export function progressText(segment: Pick<Segment, 'stage' | 'progress'>): string | null {
  if (segment.progress === null || segment.progress === undefined) return null
  const stage = segment.stage ? (STAGE_LABEL[segment.stage] ?? segment.stage) : 'Đang xử lý'
  return `${stage} · ${Math.round(segment.progress * 100)}%`
}

export function SegmentState({ segment }: { segment: Segment }) {
  const detail = progressText(segment)
  return (
    <div className="segment-state">
      <Tag color={SEGMENT_STATE_COLOR[segment.state]}>{SEGMENT_STATE_LABEL[segment.state]}</Tag>
      {detail && (
        <>
          <Progress percent={Math.round((segment.progress ?? 0) * 100)} size="small" showInfo={false} />
          <Typography.Text type="secondary" className="segment-stage">
            {detail}
          </Typography.Text>
        </>
      )}
    </div>
  )
}
