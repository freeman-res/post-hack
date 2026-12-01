import { DatePicker, Descriptions, Form, Input, InputNumber, Switch } from 'antd'
import dayjs from 'dayjs'
import type { CustomField, CustomValue } from '@/api/types'
import { formatDate, formatNumber, NO_DATA } from '@/utils/format'

/** Определение поля из ответа /branches/{id}/custom-values. */
export const valueToField = (v: CustomValue): CustomField => ({
  id: v.field_id, key: v.key, label: v.name, type: v.field_type, required: v.is_required,
})

/** Значения из API в значения формы (даты превращаем в dayjs). Ключ поля = key. */
export function toFormValues(fields: CustomField[], values: CustomValue[] = []): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const f of fields) {
    const v = values.find((x) => x.key === f.key)?.value
    out[f.key] = f.type === 'date' ? (v ? dayjs(String(v)) : undefined) : f.type === 'boolean' ? Boolean(v) : v ?? undefined
  }
  return out
}

/** Значения формы в формат API: {ключ: значение}, пустое значение это null (очищает поле). */
export function fromFormValues(fields: CustomField[], form: Record<string, unknown>): Record<string, unknown> {
  const out: Record<string, unknown> = {}
  for (const f of fields) {
    const raw = form[f.key]
    switch (f.type) {
      case 'date':
        out[f.key] = dayjs.isDayjs(raw) ? raw.format('YYYY-MM-DD') : null
        break
      case 'number':
        out[f.key] = typeof raw === 'number' ? raw : null
        break
      case 'boolean':
        out[f.key] = Boolean(raw)
        break
      default:
        out[f.key] = typeof raw === 'string' && raw.trim() ? raw.trim() : null
    }
  }
  return out
}

/** Поля формы по метаданным: новое поле из справочника появляется без правки кода. */
export function DynamicFormFields({ fields }: { fields: CustomField[] }) {
  return (
    <>
      {fields.map((f) => {
        const name = ['custom', f.key]
        const rules = f.required && f.type !== 'boolean' ? [{ required: true, message: `Заполните поле «${f.label}»` }] : []
        switch (f.type) {
          case 'number':
            return (
              <Form.Item key={f.key} label={f.label} name={name} rules={rules}>
                <InputNumber style={{ width: '100%' }} decimalSeparator="," />
              </Form.Item>
            )
          case 'date':
            return (
              <Form.Item key={f.key} label={f.label} name={name} rules={rules}>
                <DatePicker style={{ width: '100%' }} format="DD.MM.YYYY" />
              </Form.Item>
            )
          case 'boolean':
            return (
              <Form.Item key={f.key} label={f.label} name={name} valuePropName="checked">
                <Switch checkedChildren="Да" unCheckedChildren="Нет" />
              </Form.Item>
            )
          default:
            return (
              <Form.Item key={f.key} label={f.label} name={name} rules={rules}>
                <Input maxLength={255} />
              </Form.Item>
            )
        }
      })}
    </>
  )
}

function display(f: CustomField, v: CustomValue['value'] | undefined): string {
  if (v == null || v === '') return NO_DATA
  switch (f.type) {
    case 'boolean':
      return v ? 'Да' : 'Нет'
    case 'date':
      return formatDate(String(v))
    case 'number':
      return formatNumber(Number(v))
    default:
      return String(v)
  }
}

/** Просмотр значений в карточке. */
export function DynamicValuesView({ values }: { values: CustomValue[] }) {
  return (
    <Descriptions
      bordered
      size="small"
      column={{ xs: 1, md: 2 }}
      items={values.map((v) => ({ key: v.key, label: v.name, children: display(valueToField(v), v.value) }))}
    />
  )
}
