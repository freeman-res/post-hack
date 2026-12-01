import { Alert, DatePicker, Form, Input, InputNumber, Modal, Select, message } from 'antd'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import dayjs, { type Dayjs } from 'dayjs'
import { createMeter } from '@/api/resources'
import { errorMessage } from '@/api/client'
import { useResourceTypes } from '@/features/analytics/common'

interface FormValues {
  resource_type_id: number
  serial_number: string
  install_date: Dayjs
  next_verification_date?: Dayjs
  initial_reading?: number
}

export function MeterModal({ branchId, open, onClose }: { branchId: number; open: boolean; onClose: () => void }) {
  const [form] = Form.useForm<FormValues>()
  const qc = useQueryClient()
  const types = useResourceTypes()

  const mutation = useMutation({
    mutationFn: (v: FormValues) =>
      createMeter({
        branch_id: branchId,
        resource_type_id: v.resource_type_id,
        serial_number: v.serial_number.trim(),
        install_date: `${v.install_date.format('YYYY-MM-DD')}T00:00:00`,
        next_verification_date: v.next_verification_date ? `${v.next_verification_date.format('YYYY-MM-DD')}T00:00:00` : undefined,
        initial_reading: v.initial_reading ?? 0,
      }),
    onSuccess: () => {
      message.success('Счётчик добавлен')
      qc.invalidateQueries({ queryKey: ['meters'] })
      form.resetFields()
      onClose()
    },
  })

  return (
    <Modal
      open={open}
      title="Добавить счётчик"
      okText="Добавить счётчик"
      cancelText="Отмена"
      confirmLoading={mutation.isPending}
      onOk={() => form.submit()}
      onCancel={() => { form.resetFields(); mutation.reset(); onClose() }}
      destroyOnClose
      centered
    >
      <Form form={form} layout="vertical" initialValues={{ install_date: dayjs(), initial_reading: 0 }} onFinish={(v) => mutation.mutate(v)} requiredMark={false}>
        {mutation.isError && <Alert type="error" showIcon style={{ marginBottom: 16 }} message={errorMessage(mutation.error)} />}
        <Form.Item label="Ресурс" name="resource_type_id" rules={[{ required: true, message: 'Выберите ресурс' }]}>
          <Select
            placeholder="Выберите ресурс"
            loading={types.isLoading}
            options={(types.data ?? []).map((t) => ({ value: t.id, label: t.unit ? `${t.name} (${t.unit})` : t.name }))}
          />
        </Form.Item>
        <Form.Item label="Серийный номер" name="serial_number" rules={[{ required: true, whitespace: true, message: 'Введите серийный номер' }]}>
          <Input maxLength={100} />
        </Form.Item>
        <Form.Item label="Дата установки" name="install_date" rules={[{ required: true, message: 'Укажите дату установки' }]}>
          <DatePicker style={{ width: '100%' }} format="DD.MM.YYYY" />
        </Form.Item>
        <Form.Item label="Дата следующей поверки" name="next_verification_date">
          <DatePicker style={{ width: '100%' }} format="DD.MM.YYYY" />
        </Form.Item>
        <Form.Item label="Начальное показание" name="initial_reading" rules={[{ type: 'number', min: 0, message: 'Не может быть отрицательным' }]}>
          <InputNumber style={{ width: '100%' }} decimalSeparator="," />
        </Form.Item>
      </Form>
    </Modal>
  )
}
