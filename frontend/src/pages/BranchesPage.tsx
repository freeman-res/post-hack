import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Alert, Button, Flex, Input, Select, Space, Table, Tag, message } from 'antd'
import type { TablePaginationConfig } from 'antd'
import type { SorterResult } from 'antd/es/table/interface'
import { PlusOutlined } from '@ant-design/icons'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { listBranches } from '@/api/branches'
import { archiveBranch } from '@/api/branchDetails'
import type { Branch } from '@/api/types'
import { errorMessage } from '@/api/client'
import { useAuth } from '@/auth/AuthContext'
import { useScope } from '@/auth/ScopeContext'
import { canArchiveBranch, canCreateBranch, canEditBranch } from '@/auth/permissions'
import { confirmAction } from '@/components/confirm'
import { PageHeader } from '@/components/PageHeader'
import { EmptyBlock } from '@/components/QueryState'
import { BranchForm } from '@/features/branches/BranchForm'
import { ExportButton } from '@/features/branches/ExportButton'
import { useBranchTypeNames, useRegionNames } from '@/features/branches/lookups'
import { formatNumber, NO_DATA } from '@/utils/format'

interface Params {
  page: number
  pageSize: number
  search: string
  branchTypeId?: number
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
}

export default function BranchesPage() {
  const { user } = useAuth()
  const { regionId } = useScope()
  const qc = useQueryClient()
  const regionNames = useRegionNames()
  const typeNames = useBranchTypeNames()
  const [params, setParams] = useState<Params>({ page: 1, pageSize: 10, search: '' })
  const [formState, setFormState] = useState<{ open: boolean; branch: Branch | null }>({ open: false, branch: null })

  const query = useQuery({
    queryKey: ['branches', params, regionId],
    queryFn: () =>
      listBranches({
        search: params.search || undefined,
        region_id: regionId,
        branch_type_id: params.branchTypeId,
        limit: params.pageSize,
        skip: (params.page - 1) * params.pageSize,
        sort_by: params.sortBy,
        sort_order: params.sortOrder,
      }),
    placeholderData: (prev) => prev,
  })

  const onTableChange = (p: TablePaginationConfig, _f: unknown, sorter: SorterResult<Branch> | SorterResult<Branch>[]) => {
    const s = Array.isArray(sorter) ? sorter[0] : sorter
    const sortBy = s?.order && s.field ? String(s.field) : undefined
    const sortOrder = s?.order ? (s.order === 'descend' ? 'desc' : 'asc') : undefined
    setParams((prev) => ({ ...prev, page: p.current ?? 1, pageSize: p.pageSize ?? 10, sortBy, sortOrder }))
  }

  const onArchive = (b: Branch) =>
    confirmAction({
      title: `Архивировать «${b.name}»?`,
      content: 'История показаний и работ сохранится. Отделение исчезнет из рабочих списков.',
      okText: 'Архивировать',
      onOk: async () => {
        try {
          await archiveBranch(b.id)
          message.success('Отделение архивировано')
          qc.invalidateQueries({ queryKey: ['branches'] })
        } catch (e) {
          message.error(errorMessage(e))
        }
      },
    })

  const showActions = canEditBranch(user?.role) || canArchiveBranch(user?.role)

  return (
    <div className="page-narrow">
      <PageHeader
        title="Отделения"
        subtitle="Реестр отделений почтовой связи"
        extra={
          <Space wrap>
            <ExportButton />
            {canCreateBranch(user?.role) && (
              <Button type="primary" icon={<PlusOutlined />} onClick={() => setFormState({ open: true, branch: null })}>
                Создать отделение
              </Button>
            )}
          </Space>
        }
      />

      <Flex gap={12} wrap style={{ marginBottom: 16 }}>
        <Input.Search
          aria-label="Поиск по индексу, названию или адресу"
          placeholder="Индекс, название или адрес"
          allowClear
          style={{ width: 320, maxWidth: '100%' }}
          onSearch={(v) => setParams((p) => ({ ...p, search: v.trim(), page: 1 }))}
        />
        <Select
          aria-label="Тип отделения"
          placeholder="Любой тип"
          allowClear
          style={{ width: 220 }}
          options={Object.entries(typeNames).map(([id, name]) => ({ value: Number(id), label: name }))}
          onChange={(v) => setParams((p) => ({ ...p, branchTypeId: v, page: 1 }))}
        />
      </Flex>

      {query.isError && (
        <Alert
          type="error"
          showIcon
          style={{ marginBottom: 16 }}
          message="Не удалось загрузить отделения"
          description={errorMessage(query.error)}
          action={<Button size="small" onClick={() => query.refetch()}>Повторить</Button>}
        />
      )}

      <Table<Branch>
        rowKey="id"
        loading={query.isFetching}
        dataSource={query.data?.items ?? []}
        onChange={onTableChange}
        scroll={{ x: 1000 }}
        locale={{ emptyText: <EmptyBlock text="Отделения не найдены. Измените поиск или фильтры." /> }}
        pagination={{
          current: params.page,
          pageSize: params.pageSize,
          total: query.data?.total ?? 0,
          showSizeChanger: true,
          pageSizeOptions: [10, 20, 50, 100], // backend отдаёт не больше 100 записей
          showTotal: (t) => `Всего: ${t}`,
        }}
        columns={[
          { title: 'Индекс', dataIndex: 'index', sorter: true, width: 110 },
          { title: 'Название', dataIndex: 'name', sorter: true, render: (v: string, r) => <Link to={`/branches/${r.id}`}>{v}</Link> },
          { title: 'Город', dataIndex: 'city', sorter: true },
          { title: 'Адрес', dataIndex: 'address', sorter: true },
          { title: 'Регион', dataIndex: 'region_id', render: (id: number) => regionNames[id] ?? NO_DATA },
          { title: 'Тип', dataIndex: 'branch_type_id', render: (id?: number | null) => (id != null ? typeNames[id] ?? NO_DATA : NO_DATA) },
          { title: 'Площадь', dataIndex: 'area', sorter: true, align: 'right', render: (v?: number | null) => formatNumber(v, 'м²') },
          ...(showActions
            ? [
                {
                  title: 'Действия',
                  key: 'actions',
                  width: 220,
                  render: (_: unknown, b: Branch) =>
                    !b.is_archived && (
                      <Space>
                        {canEditBranch(user?.role) && <Button size="small" onClick={() => setFormState({ open: true, branch: b })}>Изменить</Button>}
                        {canArchiveBranch(user?.role) && <Button size="small" danger onClick={() => onArchive(b)}>Архивировать</Button>}
                      </Space>
                    ),
                },
              ]
            : []),
        ]}
      />

      <BranchForm open={formState.open} branch={formState.branch} onClose={() => setFormState({ open: false, branch: null })} />
    </div>
  )
}
