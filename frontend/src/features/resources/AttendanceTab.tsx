import { Alert, Button, DatePicker, Flex, Form, InputNumber, Table, message } from 'antd'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import dayjs, { type Dayjs } from 'dayjs'
import { listAttendance, saveAttendance } from '@/api/resources'
import { errorMessage } from '@/api/client'
import type { AttendanceRecord } from '@/api/types'
import { useAuth } from '@/auth/AuthContext'
import { canEnterAttendance } from '@/auth/permissions'
import { EmptyBlock } from '@/components/QueryState'
import { formatNumber } from '@/utils/format'

interface FormValues {
  period: Dayjs
  visitors: number
}

export function AttendanceTab({ branchId }: { branchId: number }) {
  const { user } = useAuth()
  const qc = useQueryClient()
  const [form] = Form.useForm<FormValues>()
  const query = useQuery({ queryKey: ['attendance', branchId], queryFn: () => listAttendance(branchId) })

  const mutation = useMutation({
    mutationFn: (v: FormValues) =>
      saveAttendance({ branch_id: branchId, year: v.period.year(), month: v.period.month() + 1, visitors_count: v.visitors }),
    onSuccess: () => {
      message.success('Посещаемость сохранена')
      qc.invalidateQueries({ queryKey: ['attendance', branchId] })
      qc.invalidateQueries({ queryKey: ['an-consumption'] })
      form.resetFields()
    },
  })

  return (
    <>
      {canEnterAttendance(user?.role) && (
        <Form form={form} layout="inline" onFinish={(v) => mutation.mutate(v)} style={{ marginBottom: 16, rowGap: 12 }} requiredMark={false}>
          <Form.Item label="Месяц" name="period" rules={[{ required: true, message: 'Выберите месяц' }]}>
            <DatePicker picker="month" format="MM.YYYY" disabledDate={(d) => d.isAfter(dayjs(), 'month')} />
          </Form.Item>
          <Form.Item
            label="Посетителей"
            name="visitors"
            rules={[{ required: true, message: 'Введите число' }, { type: 'integer', min: 0, message: 'Целое число от 0' }]}
          >
            <InputNumber precision={0} style={{ width: 140 }} />
          </Form.Item>
          <Button type="primary" htmlType="submit" loading={mutation.isPending}>Сохранить</Button>
        </Form>
      )}
      {mutation.isError && <Alert type="error" showIcon style={{ marginBottom: 16 }} message={errorMessage(mutation.error)} />}
      {query.isError ? (
        <Alert
          type="warning"
          showIcon
          message="Список посещаемости недоступен"
          description="Ввод посещаемости при этом работает. Список появится, когда backend отдаст его."
        />
      ) : (
        <Table<AttendanceRecord>
          rowKey="id"
          loading={query.isLoading}
          dataSource={query.data ?? []}
          pagination={{ pageSize: 12 }}
          locale={{ emptyText: <EmptyBlock text="Данных о посещаемости пока нет" /> }}
          columns={[
            { title: 'Период', render: (_: unknown, r) => `${String(r.month).padStart(2, '0')}.${r.year}` },
            { title: 'Посетителей', dataIndex: 'visitors_count', align: 'right', render: (v: number) => formatNumber(v) },
          ]}
        />
      )}
      <Flex style={{ marginTop: 8 }}>
        <span style={{ color: '#666', fontSize: 12 }}>Посещаемость нужна для расчёта потребления на посетителя в аналитике.</span>
      </Flex>
    </>
  )
}
