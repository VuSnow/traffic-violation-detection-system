import { useQuery } from '@tanstack/react-query'
import { Card, Space, Table, Tag, Typography } from 'antd'
import type { TableProps } from 'antd'
import { useApi } from '../api/ApiContext'
import type { Camera } from '../api/types'
import { PageTitle } from '../components/PageTitle'
import { ViolationTag } from '../components/tags'

const MOTION_LABEL = { fixed: 'Cố định', orb: 'Camera chuyển động' }

const columns: TableProps<Camera>['columns'] = [
  {
    title: 'Camera',
    key: 'name',
    render: (_, camera) => (
      <Space orientation="vertical" size={0}>
        <Typography.Text strong>{camera.name}</Typography.Text>
        <Typography.Text type="secondary" code>
          {camera.camera_id}
        </Typography.Text>
      </Space>
    ),
  },
  { title: 'Địa điểm', dataIndex: 'location', key: 'location' },
  {
    title: 'Phát hiện',
    key: 'rules',
    render: (_, camera) =>
      camera.rules.length ? camera.rules.map((rule) => <ViolationTag key={rule} type={rule} />) : <Typography.Text type="secondary">—</Typography.Text>,
  },
  { title: 'Chuyển động', key: 'motion', render: (_, camera) => (camera.motion ? MOTION_LABEL[camera.motion] : '—') },
  {
    title: 'Khung hình',
    key: 'frame',
    render: (_, camera) => (camera.frame_size ? `${camera.frame_size[0]} × ${camera.frame_size[1]}` : '—'),
  },
  {
    title: 'Hệ thống phát hiện',
    key: 'detection',
    render: (_, camera) => (
      <Space size={4} wrap>
        {camera.in_detection ? <Tag color="success">Đã cấu hình</Tag> : <Tag>Chưa có trong hệ thống phát hiện</Tag>}
        {!camera.active && <Tag color="warning">Tạm dừng</Tag>}
      </Space>
    ),
  },
]

export function CamerasPage() {
  const api = useApi()
  const cameras = useQuery({ queryKey: ['cameras'], queryFn: () => api.cameras() })
  return (
    <>
      <PageTitle title="Camera">Các camera gửi video về hệ thống và loại vi phạm mỗi camera phát hiện.</PageTitle>
      <Card>
        <Table<Camera>
          rowKey="camera_id"
          columns={columns}
          dataSource={cameras.data}
          loading={cameras.isPending}
          pagination={false}
          scroll={{ x: 'max-content' }}
        />
      </Card>
    </>
  )
}
