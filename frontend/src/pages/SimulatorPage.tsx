import { InboxOutlined, SendOutlined } from '@ant-design/icons'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Alert, Button, Card, DatePicker, Form, Progress, Select, Upload } from 'antd'
import type { UploadFile } from 'antd'
import dayjs from 'dayjs'
import type { Dayjs } from 'dayjs'
import { useState } from 'react'
import { Link } from 'react-router'
import { useApi } from '../api/ApiContext'
import type { Segment } from '../api/types'
import { PageTitle } from '../components/PageTitle'
import { errorMessage } from '../lib/errors'
import { vietnamIso, vietnamWallClock } from '../lib/format'

interface Fields {
  camera_id: string
  recorded_at: Dayjs
  files: UploadFile[]
}

export function SimulatorPage() {
  const api = useApi()
  const queryClient = useQueryClient()
  const [form] = Form.useForm<Fields>()
  const [progress, setProgress] = useState<number | null>(null)
  const [sent, setSent] = useState<Segment | null>(null)
  const cameras = useQuery({ queryKey: ['cameras'], queryFn: () => api.cameras() })
  const usable = (cameras.data ?? []).filter((c) => c.in_detection && c.active)

  const upload = useMutation({
    mutationFn: (fields: Fields) =>
      api.uploadSegment(
        {
          video: fields.files[0].originFileObj as File,
          camera_id: fields.camera_id,
          recorded_at: vietnamIso(fields.recorded_at.format('YYYY-MM-DD HH:mm:ss')),
        },
        setProgress,
      ),
    onMutate: () => {
      setSent(null)
      setProgress(0)
    },
    onSuccess: (segment) => {
      setSent(segment)
      form.setFieldValue('files', [])
      queryClient.invalidateQueries({ queryKey: ['segments'] })
    },
    onSettled: () => setProgress(null),
  })

  return (
    <>
      <PageTitle title="Giả lập camera" />
      <Alert
        type="info"
        showIcon
        title="Trang này giả lập thiết bị ghi hình ở camera"
        description="Sau này mỗi camera tự gửi một đoạn video 5–10 phút về hệ thống. Ở bản demo, chọn camera và một tệp video của camera đó để gửi như thiết bị sẽ gửi."
        style={{ marginBottom: 16 }}
      />
      <Card style={{ maxWidth: 720 }}>
        {cameras.data && (
          <Form<Fields>
            form={form}
            layout="vertical"
            onFinish={(fields) => upload.mutate(fields)}
            disabled={upload.isPending}
            initialValues={{ camera_id: usable[0]?.camera_id, recorded_at: dayjs(vietnamWallClock(new Date())), files: [] }}
          >
            <Form.Item label="Camera" name="camera_id" rules={[{ required: true, message: 'Chọn camera' }]}>
              <Select options={usable.map((c) => ({ value: c.camera_id, label: c.name }))} />
            </Form.Item>
            <Form.Item
              label="Thời điểm bắt đầu ghi (giờ Việt Nam, +07:00)"
              name="recorded_at"
              rules={[{ required: true, message: 'Chọn thời điểm bắt đầu ghi' }]}
            >
              <DatePicker showTime format="DD/MM/YYYY HH:mm:ss" style={{ width: '100%' }} />
            </Form.Item>
            <Form.Item
              label="Tệp video"
              name="files"
              valuePropName="fileList"
              getValueFromEvent={(event: { fileList: UploadFile[] }) => event.fileList.slice(-1)}
              rules={[{ validator: (_, files: UploadFile[]) => (files?.length ? Promise.resolve() : Promise.reject(new Error('Chọn một tệp video'))) }]}
            >
              <Upload.Dragger accept="video/*" maxCount={1} beforeUpload={() => false}>
                <p className="ant-upload-drag-icon">
                  <InboxOutlined />
                </p>
                <p className="ant-upload-text">Kéo tệp video vào đây hoặc bấm để chọn</p>
                <p className="ant-upload-hint">MP4 hoặc định dạng video khác, tối đa 4096 MB</p>
              </Upload.Dragger>
            </Form.Item>
            {progress !== null && <Progress percent={Math.round(progress * 100)} />}
            {upload.isError && <Alert type="error" showIcon title={errorMessage(upload.error)} style={{ marginBottom: 16 }} />}
            {sent && (
              <Alert
                type="success"
                showIcon
                title="Hệ thống đã nhận video và đưa vào hàng đợi xử lý"
                description={<Link to={`/segments/${sent.id}`}>Xem Video #{sent.id}</Link>}
                style={{ marginBottom: 16 }}
              />
            )}
            <Button type="primary" htmlType="submit" icon={<SendOutlined />} loading={upload.isPending}>
              Gửi video
            </Button>
          </Form>
        )}
      </Card>
    </>
  )
}
