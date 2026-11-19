import { Descriptions, Empty, Image } from 'antd'
import type { Case } from '../../api/types'
import { Plate } from '../../components/Plate'
import { PLATE_STATUS_LABEL } from '../../lib/labels'

/** What the OCR saw: the plate image and its reading. */
export function PlatePanel({ item }: { item: Case }) {
  return (
    <>
      {item.evidence.plate_url ? (
        <div className="plate-image">
          <Image src={item.evidence.plate_url} alt="Ảnh biển số" />
        </div>
      ) : (
        <Empty image={Empty.PRESENTED_IMAGE_SIMPLE} description="Không có ảnh biển số" />
      )}
      <Descriptions column={1} size="small" style={{ marginTop: 12 }}>
        <Descriptions.Item label="OCR đọc">{item.ocr_text ? <Plate value={item.ocr_text} /> : '—'}</Descriptions.Item>
        <Descriptions.Item label="Độ tin cậy">
          {PLATE_STATUS_LABEL[item.ocr_status]}
          {item.ocr_agreement !== null && item.ocr_agreement !== undefined && ` (${Math.round(item.ocr_agreement * 100)}% khung hình khớp)`}
        </Descriptions.Item>
      </Descriptions>
    </>
  )
}
