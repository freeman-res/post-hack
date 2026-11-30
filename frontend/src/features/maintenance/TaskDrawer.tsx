import { useState } from 'react'
import { Button, DatePicker, Descriptions, Drawer, Flex, Form, Input, InputNumber, Modal, Tag, Timeline } from 'antd'
import { useQuery } from '@tanstack/react-query'
import dayjs from 'dayjs'
import { http } from '@/api/client'
import { confirmAction } from '@/components/confirm'
import { QueryState } from '@/components/QueryState'
import { formatDate, formatRub } from '@/utils/format'
import { type HistoryRow, PERIODICITY, type Task, TASK_STATUS, useAction, useContractors, useRights } from '../common'
import { TaskForm } from './TaskForm'

export function StatusTags({ task }: { task: Task }) {
  return (
    <>
      <Tag color={TASK_STATUS[task.status].color}>{TASK_STATUS[task.status].label}</Tag>
      {task.is_overdue && <Tag color="red">Просрочено</Tag>}
    </>
  )
}

export function TaskDrawer({ taskId, onClose }: { taskId?: number; onClose: () => void }) {
  const rights = useRights()
  const contractors = useContractors(true)
  const [editing, setEditing] = useState(false)
  const [completing, setCompleting] = useState(false)
  const [form] = Form.useForm()

  const task = useQuery({
    queryKey: ['f', 'task', taskId],
    enabled: !!taskId,
    queryFn: async () => (await http.get<Task>(`/maintenance/${taskId}`)).data,
  })
  const history = useQuery({
    queryKey: ['f', 'task-history', taskId],
    enabled: !!taskId,
    queryFn: async () => (await http.get<HistoryRow[]>(`/maintenance/${taskId}/history`)).data,
  })
  const start = useAction(() => http.post(`/maintenance/${taskId}/start`), undefined, 'Работа начата')
  const cancel = useAction(() => http.patch(`/maintenance/${taskId}`, { status: 'cancelled' }), undefined, 'Работа отменена')
  const complete = useAction(
    (v: { completed_date: dayjs.Dayjs; actual_cost?: number | null; comment?: string }) =>
      http.post(`/maintenance/${taskId}/complete`, {
        completed_date: v.completed_date.format('YYYY-MM-DD'),
        actual_cost: v.actual_cost ?? null,
        comment: v.comment || null,
      }),
    () => setCompleting(false),
    'Выполнение отмечено',
  )

  const t = task.data
  const open = t?.status === 'planned' || t?.status === 'in_progress'

  return (
    <Drawer open={!!taskId} onClose={onClose} width={Math.min(600, window.innerWidth)} title={t ? t.title : 'Работа'}>
      <QueryState query={task}>
        {(item) => (
          <Flex vertical gap={16}>
            <div><StatusTags task={item} /></div>
            <Flex gap={8} wrap>
              {rights.canChangeStatus && item.status === 'planned' && (
                <Button onClick={() => start.mutate(undefined)} loading={start.isPending}>Начать</Button>
              )}
              {rights.canChangeStatus && open && (
                <Button type="primary" onClick={() => { form.resetFields(); setCompleting(true) }}>
                  Отметить выполнение
                </Button>
              )}
              {rights.canEdit && <Button onClick={() => setEditing(true)}>Изменить</Button>}
              {rights.canChangeStatus && open && (
                <Button danger onClick={() => confirmAction({ title: 'Отменить работу?', okText: 'Отменить работу', onOk: () => cancel.mutateAsync(undefined) })}>
                  Отменить
                </Button>
              )}
            </Flex>
            <Descriptions column={1} size="small" bordered>
              <Descriptions.Item label="Отделение">{item.branch_name}</Descriptions.Item>
              <Descriptions.Item label="Вид">{item.work_type_name}</Descriptions.Item>
              <Descriptions.Item label="Плановый срок">{formatDate(item.planned_date)}</Descriptions.Item>
              <Descriptions.Item label="Периодичность">{PERIODICITY[item.periodicity]}</Descriptions.Item>
              <Descriptions.Item label="Оборудование">{item.equipment_name ?? '—'}</Descriptions.Item>
              <Descriptions.Item label="Подрядчик">
                {contractors.data?.find((c) => c.id === item.contractor_id)?.name ?? '—'}
              </Descriptions.Item>
              <Descriptions.Item label="Плановая стоимость">{formatRub(item.planned_cost)}</Descriptions.Item>
              <Descriptions.Item label="Фактическая стоимость">{formatRub(item.actual_cost)}</Descriptions.Item>
              <Descriptions.Item label="Выполнено">{item.completed_date ? formatDate(item.completed_date) : '—'}</Descriptions.Item>
              <Descriptions.Item label="Описание">{item.description ?? '—'}</Descriptions.Item>
              <Descriptions.Item label="Комментарий">{item.comment ?? '—'}</Descriptions.Item>
            </Descriptions>
            <div>
              <h4>История</h4>
              <QueryState query={history} isEmpty={(h) => h.length === 0}>
                {(rows) => (
                  <Timeline
                    items={rows.map((h) => ({
                      children: (
                        <>
                          <b>{TASK_STATUS[h.new_status].label}</b>, {new Date(h.changed_at).toLocaleString('ru-RU')}
                          {h.changed_by_id === rights.user?.id && ' (вы)'}
                          {h.comment && <div>{h.comment}</div>}
                        </>
                      ),
                    }))}
                  />
                )}
              </QueryState>
            </div>
          </Flex>
        )}
      </QueryState>
      <TaskForm open={editing} task={t} onClose={() => setEditing(false)} />
      <Modal
        open={completing} title="Отметить выполнение" okText="Выполнено" cancelText="Отмена"
        confirmLoading={complete.isPending}
        onOk={() => form.validateFields().then((v) => complete.mutate(v))}
        onCancel={() => setCompleting(false)}
      >
        <Form form={form} layout="vertical" initialValues={{ completed_date: dayjs() }}>
          <Form.Item name="completed_date" label="Дата выполнения" rules={[{ required: true, message: 'Укажите дату' }]}>
            <DatePicker format="DD.MM.YYYY" style={{ width: '100%' }} disabledDate={(d) => d.isAfter(dayjs(), 'day')} />
          </Form.Item>
          <Form.Item name="actual_cost" label="Фактическая стоимость, ₽">
            <InputNumber min={0} style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="comment" label="Комментарий">
            <Input.TextArea rows={3} />
          </Form.Item>
        </Form>
      </Modal>
    </Drawer>
  )
}
