import type { ThemeConfig } from 'antd'

export const theme: ThemeConfig = {
  token: {
    colorPrimary: '#1d4ed8',
    borderRadius: 8,
    fontFamily: "'Be Vietnam Pro', 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
  },
  components: {
    Layout: { siderBg: '#0b1f3a', bodyBg: '#f3f5f9' },
    Menu: { darkItemBg: '#0b1f3a', darkSubMenuItemBg: '#0b1f3a', darkItemSelectedBg: '#1d4ed8' },
  },
}
