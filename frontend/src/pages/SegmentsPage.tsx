import { useQuery } from '@tanstack/react-query'
import { Card, Space, Table, Typography } from 'antd'
import type { TableProps } from 'antd'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useApi } from '../api/ApiContext'
import type { Segment, SegmentState as State } from '../api/types'
import { PageTitle } from '../components/PageTitle'
import { SegmentState } from '../components/tags'
import { formatBytes, formatDateTime } from '../lib/format'

export const IN_PROGRESS: State[] = ['received', 'queued', 'processing', 'importing']
export const REFRESH_MS = 3000
const PAGE_SIZE = 20

export function sourceText(segment: Segment): string {
  return segment.submitted_via === 'device' ? 'Thiết bị ghi hình' : `Web · ${segment.submitted_by?.full_name ?? ''}`
}

const columns: TableProps<Segment>['columns'] = [
  {
    title: 'Video',
    key: 'id',
    render: (_, segment) => (
      <Link to={`/segments/${segment.id}`} onClick={(event) => event.stopPropagation()}>
        Video #{segment.id}
      </Link>
    ),
  },
  { title: 'Camera', dataIndex: 'camera_name', key: 'camera' },
  { title: 'Ghi lúc', key: 'recorded', render: (_, segment) => formatDateTime(segment.recorded_at) },
  {
    title: 'Tệp',
    key: 'file',
    render: (_, segment) => (
      <Space orientation="vertical" size={0}>
        <Typography.Text>{segment.original_filename}</Typography.Text>
        <Typography.Text type="secondary">{formatBytes(segment.size_bytes)}</Typography.Text>
      </Space>
    ),
  },
  { title: 'Nguồn', key: 'source', render: (_, segment) => sourceText(segment) },
  { title: 'Trạng thái', key: 'state', width: 220, render: (_, segment) => <SegmentState segment={segment} /> },
  {
    title: 'Trường hợp',
    key: 'cases',
    align: 'right',
    render: (_, segment) => (segment.state === 'done' ? segment.case_count : '—'),
  },
  { title: 'Nhận lúc', key: 'created', render: (_, segment) => formatDateTime(segment.created_at) },
]

export function SegmentsPage() {
  const api = useApi()
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const segments = useQuery({
    queryKey: ['segments', page],
    queryFn: () => api.segments({ page, page_size: PAGE_SIZE }),
    // The list follows the worker while a segment is still on its way.
    refetchInterval: (query) => (query.state.data?.items.some((s) => IN_PROGRESS.includes(s.state)) ? REFRESH_MS : false),
  })
  return (
    <>
      <PageTitle title="Video">
        Các đoạn video camera gửi về, mới nhất trước. Danh sách tự cập nhật khi có video đang xử lý.
      </PageTitle>
      <Card>
        <Table<Segment>
          rowKey="id"
          columns={columns}
          dataSource={segments.data?.items}
          loading={segments.isPending}
          onRow={(segment) => ({ onClick: () => navigate(`/segments/${segment.id}`), className: 'clickable-row' })}
          pagination={{ current: page, pageSize: PAGE_SIZE, total: segments.data?.total, onChange: setPage, hideOnSinglePage: true }}
          scroll={{ x: 'max-content' }}
          locale={{ emptyText: 'Chưa có video nào' }}
        />
      </Card>
    </>
  )
}
