import { useEffect } from 'react'
import { DatePicker, Form, Input, InputNumber, Modal, Select } from 'antd'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { http } from '@/api/client'
import {
  type Equipment, named, PERIODICITY, type Task, toOptions, useAction, useBranches, useContractors,
  useDict, useRights, useUsers,
} from '../common'

const DATE = 'YYYY-MM-DD'

/** Создание (task не задан) или редактирование работы. */
export function TaskForm({ open, task, onClose }: { open: boolean; task?: Task; onClose: () => void }) {
  const [form] = Form.useForm()
  const { canListUsers } = useRights()
  const branches = useBranches()
  const workTypes = useDict('work_types')
  const contractors = useContractors()
  const users = useUsers()
  const branchId: number | undefined = Form.useWatch('branch_id', form) ?? task?.branch_id
  const closed = task?.status === 'done' || task?.status === 'cancelled'

  const equipment = useQuery({
    queryKey: ['f', 'equipment-options', branchId],
    enabled: open && !!branchId,
    queryFn: async () =>
      (await http.get<{ items: Equipment[] }>('/equipment', { params: { branch_id: branchId, limit: 200 } })).data.items,
  })
  const meters = useQuery({
    queryKey: ['f', 'meters', branchId],
    enabled: open && !!branchId,
    queryFn: async () =>
      (await http.get<{ id: number; serial_number: string }[]>('/meters', { params: { branch_id: branchId, limit: 100 } })).data,
  })

  const initial = task
    ? { ...task, planned_date: dayjs(task.planned_date) }
    : { planned_date: dayjs() }

  useEffect(() => {
    if (!open) return
    form.resetFields()
    form.setFieldsValue(initial)
  }, [open, task?.id])

  const save = useAction(async (values: Record<string, unknown>) => {
    const body: Record<string, unknown> = {}
    for (const [key, raw] of Object.entries(values)) {
      const value = dayjs.isDayjs(raw) ? raw.format(DATE) : raw === undefined || raw === '' ? null : raw
      if (!task) {
        if (value !== null) body[key] = value
      } else if (key !== 'branch_id' && value !== ((task as unknown as Record<string, unknown>)[key] ?? null)) {
        body[key] = value // отправляем только изменённое
      }
    }
    if (!task) return http.post('/maintenance', body)
    return http.patch(`/maintenance/${task.id}`, body)
  }, onClose)

  return (
    <Modal
      open={open}
      title={task ? `Работа №${task.id}` : 'Новая работа'}
      okText="Сохранить"
      cancelText="Отмена"
      confirmLoading={save.isPending}
      onOk={() => form.validateFields().then((v) => save.mutate(v))}
      onCancel={onClose}
      width={640}
      destroyOnClose
    >
      <Form form={form} layout="vertical" initialValues={initial}>
        <Form.Item name="branch_id" label="Отделение" rules={[{ required: true, message: 'Выберите отделение' }]}>
          <Select
            showSearch optionFilterProp="label" disabled={!!task} loading={branches.isLoading}
            options={task && !branches.data?.some((b) => b.id === task.branch_id)
              ? [{ value: task.branch_id, label: task.branch_name }]
              : named(branches.data)}
            onChange={() => form.setFieldsValue({ equipment_id: undefined, meter_id: undefined })}
          />
        </Form.Item>
        <Form.Item name="work_type_id" label="Вид работы" rules={[{ required: true, message: 'Выберите вид' }]}>
          <Select disabled={closed} options={named(workTypes.data)} />
        </Form.Item>
        <Form.Item name="title" label="Название" rules={[{ required: true, whitespace: true, message: 'Введите название' }]}>
          <Input maxLength={250} disabled={closed} />
        </Form.Item>
        <Form.Item name="planned_date" label="Плановый срок" rules={[{ required: true, message: 'Укажите срок' }]}>
          <DatePicker format="DD.MM.YYYY" style={{ width: '100%' }} disabled={closed} />
        </Form.Item>
        <Form.Item name="periodicity" label="Периодичность" tooltip="Следующий повтор появится после отметки о выполнении">
          <Select allowClear={!task} disabled={closed} placeholder="Как у вида работы" options={toOptions(PERIODICITY)} />
        </Form.Item>
        <Form.Item name="equipment_id" label="Оборудование">
          <Select allowClear disabled={closed || !branchId} options={named(equipment.data)} />
        </Form.Item>
        <Form.Item name="meter_id" label="Счётчик (для поверки)">
          <Select allowClear disabled={closed || !branchId}
            options={(meters.data ?? []).map((m) => ({ value: m.id, label: m.serial_number }))} />
        </Form.Item>
        {canListUsers && (
          <Form.Item name="responsible_user_id" label="Исполнитель">
            <Select
              allowClear showSearch optionFilterProp="label" disabled={closed}
              options={(users.data ?? [])
                .filter((u) => u.is_active && (!u.branch_id || u.branch_id === branchId))
                .map((u) => ({ value: u.id, label: u.email }))}
            />
          </Form.Item>
        )}
        <Form.Item name="contractor_id" label="Подрядчик">
          <Select allowClear disabled={closed} options={named(contractors.data)} />
        </Form.Item>
        <Form.Item name="planned_cost" label="Плановая стоимость, ₽">
          <InputNumber min={0} style={{ width: '100%' }} disabled={closed} />
        </Form.Item>
        {task && (
          <Form.Item name="actual_cost" label="Фактическая стоимость, ₽">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
        )}
        <Form.Item name="description" label="Описание">
          <Input.TextArea rows={2} disabled={closed} />
        </Form.Item>
        <Form.Item name="comment" label="Комментарий">
          <Input.TextArea rows={2} />
        </Form.Item>
      </Form>
    </Modal>
  )
}
