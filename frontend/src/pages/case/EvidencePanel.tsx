import { Alert, Card, Empty, Image, Space, Typography } from 'antd'
import type { Case, EvidenceFrame } from '../../api/types'
import { attentionMessages } from '../../lib/labels'

export const FRAME_LABEL: Record<EvidenceFrame['role'], string> = {
  before: 'Trước vi phạm',
  entry: 'Lúc vi phạm',
  after: 'Sau vi phạm',
  estimated_entry: 'Lúc vi phạm (ước lượng)',
  first_seen: 'Lần đầu thấy xe',
}

const SIGNAL_LABEL = { camera: 'đèn thật trong khung hình', simulated_overlay: 'hình đèn mô phỏng chèn vào video' }

export function EvidencePanel({ item }: { item: Case }) {
  const { evidence } = item
  if (evidence.deleted) {
    return (
      <Card title="Bằng chứng">
        <Empty description="Bằng chứng đã được xoá sau khi bác bỏ." />
      </Card>
    )
  }
  return (
    <Space orientation="vertical" size={16} style={{ width: '100%' }}>
      <Card title="Clip bằng chứng">
        {evidence.clip_url ? (
          <video className="evidence-video" src={evidence.clip_url} controls preload="metadata" />
        ) : (
          <Empty description="Không có clip" />
        )}
        <Image.PreviewGroup>
          <div className="evidence-frames">
            {evidence.frames.map((frame) => (
              <figure key={frame.role} className="evidence-frame">
                <Image src={frame.url} alt={FRAME_LABEL[frame.role]} />
                <figcaption>{FRAME_LABEL[frame.role]}</figcaption>
              </figure>
            ))}
          </div>
        </Image.PreviewGroup>
      </Card>
      <Card title="Lý do phát hiện">
        <Typography.Paragraph>
          <Typography.Text type="secondary">Hệ thống phát hiện ghi: </Typography.Text>
          <Typography.Text>{item.why}</Typography.Text>
        </Typography.Paragraph>
        {item.signal_source && (
          <Typography.Paragraph type="secondary">Tín hiệu đèn đọc từ {SIGNAL_LABEL[item.signal_source]}.</Typography.Paragraph>
        )}
        <Space orientation="vertical" size={8} style={{ width: '100%' }}>
          {attentionMessages(item.needs_attention).map((text) => (
            <Alert key={text} type="warning" showIcon title={text} />
          ))}
        </Space>
      </Card>
    </Space>
  )
}
