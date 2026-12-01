import type { ThemeConfig } from 'antd'

// Светлый рабочий фон, синий акцент. Шрифты системные: внешние CDN недоступны/нежелательны.
export const theme: ThemeConfig = {
  token: {
    colorPrimary: '#0b5cc7',
    colorInfo: '#0b5cc7',
    colorBgLayout: '#f3f6fb',
    borderRadius: 6,
    fontSize: 14,
    fontFamily: '"Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif',
  },
  components: {
    Layout: { headerBg: '#ffffff', siderBg: '#ffffff', bodyBg: '#f3f6fb' },
    Menu: { itemSelectedBg: '#e6efff', itemSelectedColor: '#0b5cc7' },
    Table: { headerBg: '#f7f9fd' },
  },
}

export const CHART_COLORS = ['#0b5cc7', '#2fa4e7', '#f2a900', '#5aa469', '#8e6bbf']
