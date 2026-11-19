import { ArrowLeftOutlined, PrinterOutlined } from '@ant-design/icons'
import { useQuery } from '@tanstack/react-query'
import { Button, Flex, Result, Skeleton } from 'antd'
import { Link, useParams } from 'react-router'
import { useApi } from '../api/ApiContext'
import { ISSUE_PLACE } from '../config'
import type { Decision } from '../api/types'
import { formatDate, formatDateTime, longDate } from '../lib/format'
import { VEHICLE_LABEL } from '../lib/labels'
import './decision.css'

const NUMBER = new Intl.NumberFormat('vi-VN')

/** The decision as an A4 document, printed to PDF by the browser (decision.css holds the print layout). */
function DecisionSheet({ d }: { d: Decision }) {
  const v = d.violation
  return (
    <article className="decision-sheet">
      <div className="decision-watermark" aria-hidden="true">
        {d.demo_notice}
      </div>
      <p className="decision-demo">{d.demo_notice}</p>
      <table className="decision-heading">
        <tbody>
          <tr>
            <td>
              <div className="upper">{d.issuer.unit}</div>
              <div className="rule" />
              <div>Số: {d.number}</div>
            </td>
            <td>
              <div className="upper strong nowrap">CỘNG HOÀ XÃ HỘI CHỦ NGHĨA VIỆT NAM</div>
              <div className="strong nowrap">Độc lập - Tự do - Hạnh phúc</div>
              <div className="rule" />
              <div className="italic">
                {ISSUE_PLACE}, {longDate(d.issued_at)}
              </div>
            </td>
          </tr>
        </tbody>
      </table>

      <h1 className="decision-title">QUYẾT ĐỊNH</h1>
      <p className="decision-subtitle">Xử phạt vi phạm hành chính về trật tự, an toàn giao thông đường bộ</p>

      <div className="decision-bases">
        {d.legal_bases.map((basis) => (
          <p key={basis}>{basis}</p>
        ))}
        <p>
          Căn cứ kết quả ghi nhận bằng thiết bị kỹ thuật nghiệp vụ (camera giám sát): trường hợp số {v.case_id}, mã sự kiện {v.event_id};
        </p>
      </div>

      <p>
        Tôi: <b>{d.issuer.full_name}</b>, chức vụ: {d.issuer.title}, đơn vị: {d.issuer.unit}.
      </p>

      <h2 className="decision-decides">QUYẾT ĐỊNH:</h2>
      <p>
        <b>Điều 1.</b> Xử phạt vi phạm hành chính đối với:
      </p>
      <dl className="decision-fields">
        <dt>Họ và tên:</dt>
        <dd>
          <b>{d.owner.full_name}</b>
        </dd>
        <dt>Ngày sinh:</dt>
        <dd>{formatDate(d.owner.date_of_birth)}</dd>
        <dt>Số định danh cá nhân:</dt>
        <dd>{d.owner.id_number}</dd>
        <dt>Nơi ở:</dt>
        <dd>{d.owner.address}</dd>
        <dt>Điện thoại, email:</dt>
        <dd>
          {d.owner.phone} · {d.owner.email}
        </dd>
        <dt>Là chủ phương tiện:</dt>
        <dd>
          {VEHICLE_LABEL[d.vehicle.vehicle_type]} {d.vehicle.brand} {d.vehicle.model}, màu {d.vehicle.color.toLowerCase()}, biển số{' '}
          <b>{d.vehicle.plate_display}</b>
        </dd>
      </dl>
      <ol className="decision-items">
        <li>Đã thực hiện hành vi vi phạm hành chính: {v.description}.</li>
        <li>
          Thời gian, địa điểm: lúc {formatDateTime(v.trigger_at)}, tại {v.location} (ghi nhận bởi {v.camera_name}).
        </li>
        <li>
          Quy định tại: <span>{d.provision}</span>
        </li>
        <li>
          Hình thức xử phạt: phạt tiền. Mức phạt:{' '}
          <b>
            {NUMBER.format(d.amount)} đồng (bằng chữ: {d.amount_in_words})
          </b>
          .
        </li>
      </ol>
      <p>
        <b>Điều 2.</b> Quyết định này có hiệu lực kể từ ngày ký. Người bị xử phạt phải nộp tiền phạt trong thời hạn 10 ngày kể từ ngày
        nhận được quyết định; quá thời hạn trên sẽ bị cưỡng chế thi hành theo quy định của pháp luật.
      </p>
      <p>
        <b>Điều 3.</b> Quyết định này được giao cho người bị xử phạt để chấp hành. Người bị xử phạt có quyền khiếu nại, khởi kiện đối
        với quyết định này theo quy định của pháp luật.
      </p>

      <div className="decision-signature" aria-label="Chữ ký người ra quyết định">
        <div className="strong">NGƯỜI RA QUYẾT ĐỊNH</div>
        <div className="strong">{d.issuer.title.toUpperCase()}</div>
        <div className="italic">(Ký, ghi rõ họ tên)</div>
        <div className="signature-space" />
        <div className="strong">{d.issuer.full_name}</div>
      </div>
    </article>
  )
}

export function DecisionPage() {
  const api = useApi()
  const id = Number(useParams().decisionId)
  const decision = useQuery({ queryKey: ['decision', id], queryFn: () => api.decision(id) })
  if (decision.isPending) return <Skeleton active />
  if (decision.isError) return <Result status="404" title="Không tìm thấy quyết định" />
  const d = decision.data

  return (
    <>
      <Flex className="no-print" justify="space-between" align="center" gap={12} wrap style={{ marginBottom: 16 }}>
        <Link to={`/cases/${d.violation.case_id}`}>
          <ArrowLeftOutlined /> Trường hợp #{d.violation.case_id}
        </Link>
        <Button type="primary" icon={<PrinterOutlined />} onClick={() => window.print()}>
          In / Lưu PDF
        </Button>
      </Flex>
      <DecisionSheet d={d} />
    </>
  )
}
