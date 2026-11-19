import { Typography } from 'antd'
import { Plate } from '../../components/Plate'
import { isVietnamesePlate, plateError } from '../../lib/plates'

/** Under a plate input: the form that will be kept, and a warning when it is not a Vietnamese plate. */
export function PlateHints({ value }: { value?: string }) {
  if (!value || plateError(value)) return null
  return (
    <div className="plate-hints">
      <Typography.Text type="secondary">
        Sẽ lưu: <Plate value={value} />
      </Typography.Text>
      {!isVietnamesePlate(value) && <Typography.Text type="warning">Biển số không theo mẫu biển số Việt Nam</Typography.Text>}
    </div>
  )
}
