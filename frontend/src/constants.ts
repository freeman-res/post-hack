// Единицы разных ресурсов никогда не складываем: суммируем только рубли.
export const RESOURCES = {
  electricity: { label: 'Электричество', unit: 'кВт·ч' },
  heat: { label: 'Тепло', unit: 'Гкал' },
  water: { label: 'Вода', unit: 'м³' },
  gas: { label: 'Газ', unit: 'м³' },
} as const

export type ResourceKey = keyof typeof RESOURCES
