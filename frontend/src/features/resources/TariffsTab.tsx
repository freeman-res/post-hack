import { useState } from 'react'
import { Alert, Button, DatePicker, Flex, Form, InputNumber, Modal, Select, Table, Tag, message } from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import dayjs, { type Dayjs } from 'dayjs'
import { listTariffs, createTariff } from '@/api/resources'
import { errorMessage } from '@/api/client'
import type { Tariff } from '@/api/types'
import { useAuth } from '@/auth/AuthContext'
import { canManageTariffs } from '@/auth/permissions'
import { EmptyBlock, ErrorBlock } from '@/components/QueryState'
import { useResourceTypes } from '@/features/analytics/common'
import { formatDate, formatNumber } from '@/utils/format'

interface FormValues {
  resource_type_id: number
  price: number
  valid_from: Dayjs
  valid_to?: Dayjs
}

export function TariffsTab() {
  const { user } = useAuth()
  const qc = useQueryClient()
  const types = useResourceTypes()
  const [open, setOpen] = useState(false)
  const [form] = Form.useForm<FormValues>()
  const query = useQuery({ queryKey: ['tariffs'], queryFn: listTariffs })
  const typeOf = (id: number) => types.data?.find((t) => t.id === id)

  const mutation = useMutation({
    mutationFn: (v: FormValues) =>
      createTariff({
        resource_type_id: v.resource_type_id,
        price: v.price,
        valid_from: `${v.valid_from.format('YYYY-MM-DD')}T00:00:00`,
        valid_to: v.valid_to ? `${v.valid_to.format('YYYY-MM-DD')}T00:00:00` : undefined,
      }),
    onSuccess: () => {
      message.success('Тариф добавлен')
      qc.invalidateQueries({ queryKey: ['tariffs'] })
      form.resetFields()
      setOpen(false)
    },
  })

  if (query.isError) return <ErrorBlock error={query.error} onRetry={() => query.refetch()} />

  const status = (t: Tariff) => {
    const now = dayjs()
    if (dayjs(t.valid_from).isAfter(now)) return <Tag color="blue">Будет действовать</Tag>
    if (t.valid_to && dayjs(t.valid_to).isBefore(now)) return <Tag>Не действует</Tag>
    return <Tag color="green">Действует</Tag>
  }

  return (
    <>
      {canManageTariffs(user?.role) && (
        <Flex justify="flex-end" style={{ marginBottom: 12 }}>
          <Button icon={<PlusOutlined />} onClick={() => setOpen(true)}>Добавить тариф</Button>
        </Flex>
      )}
      <Table<Tariff>
        rowKey="id"
        loading={query.isLoading}
        dataSource={query.data ?? []}
        pagination={{ pageSize: 10 }}
        scroll={{ x: 640 }}
        locale={{ emptyText: <EmptyBlock text="Тарифов пока нет. Без тарифа стоимость показаний не рассчитывается." /> }}
        columns={[
          { title: 'Ресурс', dataIndex: 'resource_type_id', render: (id: number) => typeOf(id)?.name ?? `Ресурс №${id}` },
          { title: 'Цена', dataIndex: 'price', align: 'right', render: (v: number | string, t) => `${formatNumber(v)} ₽ за ${typeOf(t.resource_type_id)?.unit || 'ед.'}` },
          { title: 'Действует с', dataIndex: 'valid_from', sorter: (a, b) => a.valid_from.localeCompare(b.valid_from), render: (v: string) => formatDate(v) },
          { title: 'Действует по', dataIndex: 'valid_to', render: (v: string | null) => (v ? formatDate(v) : 'бессрочно') },
          { title: 'Статус', render: (_: unknown, t) => status(t) },
        ]}
      />
      <Modal
        open={open}
        title="Новый тариф"
        okText="Добавить тариф"
        cancelText="Отмена"
        confirmLoading={mutation.isPending}
        onOk={() => form.submit()}
        onCancel={() => { form.resetFields(); mutation.reset(); setOpen(false) }}
        destroyOnClose
        centered
      >
        <Form form={form} layout="vertical" onFinish={(v) => mutation.mutate(v)} requiredMark={false}>
          {mutation.isError && <Alert type="error" showIcon style={{ marginBottom: 16 }} message={errorMessage(mutation.error)} />}
          <Form.Item label="Ресурс" name="resource_type_id" rules={[{ required: true, message: 'Выберите ресурс' }]}>
            <Select placeholder="Выберите ресурс" options={(types.data ?? []).map((t) => ({ value: t.id, label: t.name }))} />
          </Form.Item>
          <Form.Item label="Цена за единицу, ₽" name="price" rules={[{ required: true, message: 'Введите цену' }, { type: 'number', min: 0.0001, message: 'Цена больше 0' }]}>
            <InputNumber style={{ width: '100%' }} decimalSeparator="," />
          </Form.Item>
          <Form.Item label="Действует с" name="valid_from" rules={[{ required: true, message: 'Укажите дату начала' }]}>
            <DatePicker style={{ width: '100%' }} format="DD.MM.YYYY" />
          </Form.Item>
          <Form.Item
            label="Действует по (необязательно)"
            name="valid_to"
            dependencies={['valid_from']}
            rules={[
              ({ getFieldValue }) => ({
                validator: (_, v: Dayjs | undefined) =>
                  !v || !getFieldValue('valid_from') || !v.isBefore(getFieldValue('valid_from'), 'day')
                    ? Promise.resolve()
                    : Promise.reject(new Error('Дата окончания раньше даты начала')),
              }),
            ]}
          >
            <DatePicker style={{ width: '100%' }} format="DD.MM.YYYY" />
          </Form.Item>
        </Form>
      </Modal>
    </>
  )
}
