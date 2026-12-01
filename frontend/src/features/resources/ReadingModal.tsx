import { Alert, DatePicker, Form, InputNumber, Modal, message } from 'antd'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import dayjs, { type Dayjs } from 'dayjs'
import { createReading } from '@/api/resources'
import { errorMessage } from '@/api/client'
import type { Meter } from '@/api/types'
import { useResourceTypes } from '@/features/analytics/common'
import { formatDate, formatNumber, formatRub } from '@/utils/format'

interface FormValues {
  value: number
  date: Dayjs
}

export function ReadingModal({ meter, onClose }: { meter: Meter | null; onClose: () => void }) {
  const [form] = Form.useForm<FormValues>()
  const qc = useQueryClient()
  const type = useResourceTypes().data?.find((t) => t.id === meter?.resource_type_id)
  const unit = type?.unit ?? ''

  const mutation = useMutation({
    mutationFn: (v: FormValues) =>
      createReading({ meter_id: meter!.id, reading_date: `${v.date.format('YYYY-MM-DD')}T00:00:00`, value: v.value }),
    onSuccess: (res) => {
      const calc = res.tariff_missing
        ? `Расход: ${formatNumber(res.consumption, unit)}. Тариф на эту дату не задан, стоимость не рассчитана.`
        : `Расход: ${formatNumber(res.consumption, unit)}, стоимость: ${formatRub(res.cost)}.`
      if (res.tariff_missing) message.warning(`Показание сохранено. ${calc}`, 8)
      else message.success(`Показание сохранено. ${calc}`, 6)
      qc.invalidateQueries({ queryKey: ['meters'] })
      qc.invalidateQueries({ queryKey: ['an-consumption'] })
      form.resetFields()
      onClose()
    },
  })

  return (
    <Modal
      open={!!meter}
      title={meter ? `Новое показание: ${type?.name ?? `ресурс №${meter.resource_type_id}`}` : ''}
      okText="Сохранить показание"
      cancelText="Отмена"
      confirmLoading={mutation.isPending}
      onOk={() => form.submit()}
      onCancel={() => { form.resetFields(); mutation.reset(); onClose() }}
      destroyOnClose
      centered
    >
      {meter && (
        <Form form={form} layout="vertical" initialValues={{ date: dayjs() }} onFinish={(v) => mutation.mutate(v)} requiredMark={false}>
          <Alert
            type="info"
            style={{ marginBottom: 16 }}
            message={
              meter.last_reading
                ? `Предыдущее показание: ${formatNumber(meter.last_reading.value, unit)} от ${formatDate(meter.last_reading.date)}`
                : 'Показаний ещё не было: первое станет базой для расчёта'
            }
          />
          {mutation.isError && <Alert type="error" showIcon style={{ marginBottom: 16 }} message={errorMessage(mutation.error)} />}
          <Form.Item
            label={unit ? `Показание, ${unit}` : 'Показание'}
            name="value"
            rules={[
              { required: true, message: 'Введите показание' },
              { type: 'number', min: 0, message: 'Показание не может быть отрицательным' },
              {
                validator: (_, v) =>
                  v != null && meter.last_reading && v < meter.last_reading.value
                    ? Promise.reject(new Error('Меньше предыдущего. Для замены или сброса счётчика нужна отдельная операция'))
                    : Promise.resolve(),
              },
            ]}
          >
            <InputNumber size="large" style={{ width: '100%' }} decimalSeparator="," autoFocus />
          </Form.Item>
          <Form.Item label="Дата показания" name="date" rules={[{ required: true, message: 'Укажите дату' }]}>
            <DatePicker size="large" style={{ width: '100%' }} format="DD.MM.YYYY" allowClear={false} disabledDate={(d) => d.isAfter(dayjs(), 'day')} />
          </Form.Item>
        </Form>
      )}
    </Modal>
  )
}
