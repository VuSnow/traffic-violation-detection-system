import { Flex, Typography } from 'antd'
import type { ReactNode } from 'react'

export function PageTitle({ title, extra, children }: { title: ReactNode; extra?: ReactNode; children?: ReactNode }) {
  return (
    <Flex justify="space-between" align="flex-start" gap={16} wrap style={{ marginBottom: 20 }}>
      <div>
        <Typography.Title level={3} style={{ margin: 0 }}>
          {title}
        </Typography.Title>
        {children && <Typography.Text type="secondary">{children}</Typography.Text>}
      </div>
      {extra}
    </Flex>
  )
}
