import { useState } from 'react'
import { Button, Checkbox, Flex, Form, Input, Modal, Select, Table, Tabs, Tag } from 'antd'
import type { ColumnsType } from 'antd/es/table'
import { useQuery } from '@tanstack/react-query'
import { http } from '@/api/client'
import { confirmAction } from '@/components/confirm'
import { PageHeader } from '@/components/PageHeader'
import { ErrorBlock } from '@/components/QueryState'
import {
  type Contractor, type DictItem, type FieldType, type Kind, LiveOnly, named, PERIODICITY, toOptions,
  useAction, useContractors, useDict,
} from '../common'

const KINDS: Record<Kind, string> = {
  branch_types: 'Виды объектов',
  resource_types: 'Ресурсы',
  equipment_types: 'Типы оборудования',
  work_types: 'Виды работ',
}
const FIELD_TYPES: Record<FieldType, string> = { text: 'Текст', number: 'Число', date: 'Дата', boolean: 'Да/нет' }

interface CustomField {
  id: number
  name: string
  key: string
  field_type: FieldType
  branch_type_id: number | null
  is_required: boolean
  is_active: boolean
  is_archived: boolean
}

type Row = { id: number; name: string; is_archived: boolean }
interface Input_ {
  name: string
  label: string
  required?: boolean
  options?: { value: string | number | boolean; label: string }[]
  createOnly?: boolean
  pattern?: RegExp
  hint?: string
}

/** Общий редактор: таблица, добавление, изменение, архив вместо удаления. */
function Editor<T extends Row>({ url, rows, loading, error, columns, inputs, defaults }: {
  url: string
  rows: T[]
  loading: boolean
  error: unknown
  columns: ColumnsType<T>
  inputs: Input_[]
  defaults?: Record<string, unknown>
}) {
  const [form] = Form.useForm()
  const [editing, setEditing] = useState<T | 'new'>()
  const item = editing && editing !== 'new' ? editing : undefined

  const save = useAction(async (values: Record<string, unknown>) => {
    const body = Object.fromEntries(
      Object.entries(values)
        .map(([k, v]) => [k, v === undefined || v === '' ? null : v] as const)
        .filter(([k, v]) => (item ? v !== ((item as unknown as Record<string, unknown>)[k] ?? null) : v !== null)),
    )
    return item ? http.patch(`${url}/${item.id}`, body) : http.post(url, body)
  }, () => setEditing(undefined))
  const archive = useAction((r: T) => http.patch(`${url}/${r.id}`, { is_archived: !r.is_archived }))

  if (error) return <ErrorBlock error={error} />
  return (
    <>
      <Button type="primary" style={{ marginBottom: 12 }} onClick={() => setEditing('new')}>Добавить</Button>
      <Table<T>
        rowKey="id" loading={loading} dataSource={rows} scroll={{ x: 700 }} pagination={{ pageSize: 20, hideOnSinglePage: true }}
        columns={[
          ...columns,
          { title: 'Статус', key: 'st', render: (_, r) => (r.is_archived ? <Tag>В архиве</Tag> : <Tag color="green">Действует</Tag>) },
          {
            title: 'Действия', key: 'actions',
            render: (_, r) => (
              <Flex gap={4}>
                <Button size="small" onClick={() => setEditing(r)}>Изменить</Button>
                <Button size="small" danger={!r.is_archived}
                  onClick={() => confirmAction({ title: r.is_archived ? 'Вернуть из архива?' : 'Убрать в архив?', onOk: () => archive.mutateAsync(r) })}>
                  {r.is_archived ? 'Вернуть' : 'В архив'}
                </Button>
              </Flex>
            ),
          },
        ]}
      />
      <Modal open={!!editing} title={item ? item.name : 'Новая запись'} okText="Сохранить" cancelText="Отмена" destroyOnClose
        confirmLoading={save.isPending} onCancel={() => setEditing(undefined)}
        onOk={() => form.validateFields().then((v) => save.mutate(v))}>
        <Form key={item?.id ?? 'new'} form={form} layout="vertical" preserve={false}
          initialValues={item ? (item as unknown as Record<string, unknown>) : defaults}>
          {inputs.map((i) => (
            <Form.Item key={i.name} name={i.name} label={i.label} extra={i.hint}
              rules={[
                ...(i.required ? [{ required: true, message: 'Заполните поле' }] : []),
                ...(i.pattern ? [{ pattern: i.pattern, message: 'Латиница, цифры и _, начинается с буквы' }] : []),
              ]}>
              {i.options
                ? <Select allowClear={!i.required} options={i.options} disabled={i.createOnly && !!item} />
                : <Input disabled={i.createOnly && !!item} />}
            </Form.Item>
          ))}
        </Form>
      </Modal>
    </>
  )
}

function Dictionary({ kind }: { kind: Kind }) {
  const query = useDict(kind, true)
  const columns: ColumnsType<DictItem> = [{ title: 'Название', dataIndex: 'name' }]
  const inputs: Input_[] = [{ name: 'name', label: 'Название', required: true }]
  if (kind === 'resource_types') {
    columns.push({ title: 'Единица', dataIndex: 'unit' })
    inputs.push({ name: 'unit', label: 'Единица измерения', required: true })
  }
  if (kind === 'equipment_types' || kind === 'work_types') {
    columns.push({ title: 'Описание', dataIndex: 'description' })
    inputs.push({ name: 'description', label: 'Описание' })
  }
  if (kind === 'work_types') {
    columns.push({ title: 'Периодичность', dataIndex: 'default_periodicity', render: (v: keyof typeof PERIODICITY) => PERIODICITY[v] })
    inputs.push({ name: 'default_periodicity', label: 'Периодичность по умолчанию', required: true, options: toOptions(PERIODICITY) })
  }
  return (
    <Editor<DictItem> url={`/dictionaries/${kind}`} rows={query.data ?? []} loading={query.isLoading} error={query.error}
      columns={columns} inputs={inputs} defaults={kind === 'work_types' ? { default_periodicity: 'once' } : undefined} />
  )
}

function Contractors() {
  const query = useContractors(true)
  return (
    <Editor<Contractor> url="/contractors" rows={query.data ?? []} loading={query.isLoading} error={query.error}
      columns={[
        { title: 'Название', dataIndex: 'name' },
        { title: 'Контактное лицо', dataIndex: 'contact_person' },
        { title: 'Телефон', dataIndex: 'phone' },
        { title: 'Эл. почта', dataIndex: 'email' },
      ]}
      inputs={[
        { name: 'name', label: 'Название', required: true },
        { name: 'contact_person', label: 'Контактное лицо' },
        { name: 'phone', label: 'Телефон' },
        { name: 'email', label: 'Эл. почта' },
      ]} />
  )
}

function CustomFields() {
  const branchTypes = useDict('branch_types')
  const query = useQuery({
    queryKey: ['f', 'custom-fields'],
    queryFn: async () => (await http.get<CustomField[]>('/custom-fields', { params: { include_archived: true } })).data,
  })
  const yesNo = [{ value: true, label: 'Да' }, { value: false, label: 'Нет' }]
  return (
    <Editor<CustomField> url="/custom-fields" rows={query.data ?? []} loading={query.isLoading} error={query.error}
      defaults={{ field_type: 'text', is_required: false, is_active: true }}
      columns={[
        { title: 'Название', dataIndex: 'name' },
        { title: 'Ключ', dataIndex: 'key' },
        { title: 'Тип', dataIndex: 'field_type', render: (v: FieldType) => FIELD_TYPES[v] },
        { title: 'Где действует', dataIndex: 'branch_type_id', render: (v: number | null) => (v ? branchTypes.data?.find((t) => t.id === v)?.name ?? `№${v}` : 'Все отделения') },
        { title: 'Обязательное', dataIndex: 'is_required', render: (v: boolean) => (v ? 'Да' : 'Нет') },
        { title: 'Активно', dataIndex: 'is_active', render: (v: boolean) => (v ? 'Да' : 'Нет') },
      ]}
      inputs={[
        { name: 'name', label: 'Название', required: true },
        { name: 'key', label: 'Ключ', required: true, createOnly: true, pattern: /^[a-z][a-z0-9_]{0,62}$/, hint: 'Например: boiler_year. Потом не меняется.' },
        { name: 'field_type', label: 'Тип', required: true, options: toOptions(FIELD_TYPES) },
        { name: 'branch_type_id', label: 'Вид объекта', hint: 'Пусто: для всех отделений', options: named(branchTypes.data) },
        { name: 'is_required', label: 'Обязательное', required: true, options: yesNo },
        { name: 'is_active', label: 'Активно', required: true, options: yesNo },
      ]} />
  )
}

export default function DictionariesPage() {
  return (
    <div className="page-narrow">
      <PageHeader title="Справочники" subtitle="Новые виды и поля появляются в формах без изменения кода" />
      <LiveOnly>
        <Tabs destroyInactiveTabPane items={[
          ...(Object.keys(KINDS) as Kind[]).map((k) => ({ key: k, label: KINDS[k], children: <Dictionary kind={k} /> })),
          { key: 'contractors', label: 'Подрядчики', children: <Contractors /> },
          { key: 'fields', label: 'Поля отделений', children: <CustomFields /> },
        ]} />
      </LiveOnly>
    </div>
  )
}
