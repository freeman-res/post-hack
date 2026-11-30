export const API_URL: string = import.meta.env.VITE_API_URL ?? '/api'

export type MockModule = 'auth' | 'branches' | 'analytics' | 'resources' | 'maintenance' | 'agent'

/** true, если модуль работает на моках (см. .env). */
export const isMock = (module: MockModule): boolean =>
  import.meta.env[`VITE_MOCK_${module.toUpperCase()}`] === 'true'
