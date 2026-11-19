import { useQuery } from '@tanstack/react-query'
import { Card, Table } from 'antd'
import type { TableProps } from 'antd'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { useApi } from '../api/ApiContext'
import type { DecisionSummary } from '../api/types'
import { PageTitle } from '../components/PageTitle'
import { Plate } from '../components/Plate'
import { ViolationTag } from '../components/tags'
import { formatDateTime, formatMoney } from '../lib/format'

const PAGE_SIZE = 20

const columns: TableProps<DecisionSummary>['columns'] = [
  {
    title: 'Số quyết định',
    key: 'number',
    render: (_, d) => (
      <Link to={`/decisions/${d.id}`} onClick={(event) => event.stopPropagation()}>
        {d.number}
      </Link>
    ),
  },
  { title: 'Ban hành lúc', key: 'issued', render: (_, d) => formatDateTime(d.issued_at) },
  { title: 'Người vi phạm', dataIndex: 'owner_name', key: 'owner' },
  { title: 'Biển số', key: 'plate', render: (_, d) => <Plate value={d.plate} /> },
  { title: 'Vi phạm', key: 'type', render: (_, d) => <ViolationTag type={d.violation_type} /> },
  { title: 'Số tiền', key: 'amount', align: 'right', render: (_, d) => formatMoney(d.amount) },
  {
    title: 'Trường hợp',
    key: 'case',
    render: (_, d) => (
      <Link to={`/cases/${d.case_id}`} onClick={(event) => event.stopPropagation()}>
        #{d.case_id}
      </Link>
    ),
  },
]

export function DecisionsPage() {
  const api = useApi()
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const decisions = useQuery({ queryKey: ['decisions', page], queryFn: () => api.decisions({ page, page_size: PAGE_SIZE }) })
  return (
    <>
      <PageTitle title="Quyết định xử phạt">Các quyết định đã ban hành, mới nhất trước. Quyết định đã ban hành không sửa hoặc xoá được.</PageTitle>
      <Card>
        <Table<DecisionSummary>
          rowKey="id"
          columns={columns}
          dataSource={decisions.data?.items}
          loading={decisions.isPending}
          onRow={(d) => ({ onClick: () => navigate(`/decisions/${d.id}`), className: 'clickable-row' })}
          pagination={{ current: page, pageSize: PAGE_SIZE, total: decisions.data?.total, onChange: setPage, hideOnSinglePage: true }}
          scroll={{ x: 'max-content' }}
          locale={{ emptyText: 'Chưa có quyết định nào' }}
        />
      </Card>
    </>
  )
}
