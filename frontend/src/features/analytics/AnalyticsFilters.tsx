import { useEffect, useState } from 'react'
import { DatePicker, Flex, InputNumber, Select, Space } from 'antd'
import { useResourceTypes, type Filters } from './common'

function ThresholdInput({ value, onCommit }: { value: number; onCommit: (v: number) => void }) {
  const [local, setLocal] = useState<number | null>(value)
  useEffect(() => setLocal(value), [value])
  const commit = () => onCommit(local ?? 30)
  return (
    <Space>
      <label htmlFor="threshold">Порог отклонения, %</label>
      <InputNumber id="threshold" min={0} max={1000} value={local} onChange={setLocal} onBlur={commit} onPressEnter={commit} style={{ width: 90 }} />
    </Space>
  )
}

export function AnalyticsFilters({
  value, onChange, showThreshold = false, showResource = true,
}: { value: Filters; onChange: (f: Filters) => void; showThreshold?: boolean; showResource?: boolean }) {
  const types = useResourceTypes()
  return (
    <Flex gap={12} wrap align="center" style={{ marginBottom: 16 }}>
      <DatePicker.RangePicker
        picker="month"
        aria-label="Период"
        allowClear={false}
        format="MM.YYYY"
        value={value.range}
        onChange={(v) => v?.[0] && v[1] && onChange({ ...value, range: [v[0], v[1]] })}
      />
      {showResource && (
        <Select
          aria-label="Ресурс"
          placeholder="Все ресурсы"
          allowClear
          style={{ width: 200 }}
          value={value.resourceTypeId}
          options={(types.data ?? []).map((t) => ({ value: t.id, label: `${t.name} (${t.unit})` }))}
          onChange={(v) => onChange({ ...value, resourceTypeId: v })}
        />
      )}
      {showThreshold && <ThresholdInput value={value.threshold} onCommit={(v) => onChange({ ...value, threshold: v })} />}
    </Flex>
  )
}
