import { useQuery } from '@tanstack/react-query'
import { Card, DatePicker, Flex, Input, Radio, Select } from 'antd'
import dayjs from 'dayjs'
import { useSearchParams } from 'react-router'
import { useApi } from '../api/ApiContext'
import type { CaseFilters } from '../api/ReviewApi'
import type { CaseStatus, ViolationType } from '../api/types'
import { CasesTable } from '../components/CasesTable'
import { PageTitle } from '../components/PageTitle'
import { CASE_STATUS_LABEL, VIOLATION_LABEL } from '../lib/labels'

const PAGE_SIZE = 20
const STATUSES = Object.keys(CASE_STATUS_LABEL) as CaseStatus[]

// The filters live in the address, so the back button and a shared link keep them.
function filtersFrom(params: URLSearchParams): CaseFilters {
  const value = (name: string) => params.get(name) || undefined
  return {
    status: value('status') as CaseStatus | undefined,
    violation_type: value('violation_type') as ViolationType | undefined,
    camera_id: value('camera_id'),
    date_from: value('date_from'),
    date_to: value('date_to'),
    q: value('q'),
    page: Number(params.get('page') ?? 1),
    page_size: PAGE_SIZE,
  }
}

export function CasesPage() {
  const api = useApi()
  const [params, setParams] = useSearchParams()
  const filters = filtersFrom(params)
  const cases = useQuery({ queryKey: ['cases', filters], queryFn: () => api.cases(filters) })
  const cameras = useQuery({ queryKey: ['cameras'], queryFn: () => api.cameras() })

  function update(changes: Record<string, string | undefined>) {
    const next = new URLSearchParams(params)
    for (const [name, value] of Object.entries(changes)) {
      if (value) next.set(name, value)
      else next.delete(name)
    }
    if (!('page' in changes)) next.delete('page')
    setParams(next)
  }

  return (
    <>
      <PageTitle title="Trường hợp vi phạm">Các trường hợp hệ thống phát hiện, mới nhất trước.</PageTitle>
      <Card>
        <Flex gap={12} wrap style={{ marginBottom: 16 }}>
          <Radio.Group
            optionType="button"
            value={filters.status ?? ''}
            onChange={(event) => update({ status: event.target.value })}
            options={[{ value: '', label: 'Tất cả' }, ...STATUSES.map((s) => ({ value: s, label: CASE_STATUS_LABEL[s] }))]}
          />
          <Select
            allowClear
            placeholder="Loại vi phạm"
            style={{ minWidth: 160 }}
            value={filters.violation_type}
            onChange={(value) => update({ violation_type: value })}
            options={(Object.keys(VIOLATION_LABEL) as ViolationType[]).map((v) => ({ value: v, label: VIOLATION_LABEL[v] }))}
          />
          <Select
            allowClear
            placeholder="Camera"
            style={{ minWidth: 200 }}
            value={filters.camera_id}
            onChange={(value) => update({ camera_id: value })}
            options={(cameras.data ?? []).map((c) => ({ value: c.camera_id, label: c.name }))}
          />
          <DatePicker.RangePicker
            format="DD/MM/YYYY"
            placeholder={['Từ ngày', 'Đến ngày']}
            value={filters.date_from && filters.date_to ? [dayjs(filters.date_from), dayjs(filters.date_to)] : null}
            onChange={(range) =>
              update({ date_from: range?.[0]?.format('YYYY-MM-DD'), date_to: range?.[1]?.format('YYYY-MM-DD') })
            }
          />
          <Input.Search
            allowClear
            placeholder="Tìm theo biển số"
            style={{ width: 220 }}
            defaultValue={filters.q}
            onSearch={(value) => update({ q: value.trim() || undefined })}
          />
        </Flex>
        <CasesTable
          items={cases.data?.items ?? []}
          loading={cases.isPending}
          pagination={{
            current: filters.page,
            pageSize: PAGE_SIZE,
            total: cases.data?.total,
            hideOnSinglePage: true,
            onChange: (page) => update({ page: String(page) }),
          }}
        />
      </Card>
    </>
  )
}
