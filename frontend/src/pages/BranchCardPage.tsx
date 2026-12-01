import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Alert, Button, Descriptions, Empty, Flex, Image, Tabs, Tag, Typography, Upload, message } from 'antd'
import { ArrowLeftOutlined, EditOutlined, InboxOutlined, UploadOutlined } from '@ant-design/icons'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { archiveBranch, getBranch, getCustomValues, listPhotos, uploadPhoto } from '@/api/branchDetails'
import { errorMessage } from '@/api/client'
import type { Branch } from '@/api/types'
import { useAuth } from '@/auth/AuthContext'
import { canArchiveBranch, canEditBranch } from '@/auth/permissions'
import { confirmAction } from '@/components/confirm'
import { PageHeader } from '@/components/PageHeader'
import { ErrorBlock, LoadingBlock } from '@/components/QueryState'
import { DynamicValuesView } from '@/features/branches/DynamicFields'
import { BranchForm } from '@/features/branches/BranchForm'
import { BranchAnalytics, BranchRecommendations } from '@/features/analytics/BranchAnalytics'
import { WorksPanel } from '@/features/maintenance/WorksPanel'
import { EquipmentTable } from '@/features/maintenance/EquipmentPage'
import { HistoryTab } from '@/features/resources/HistoryTab'
import { MetersTab } from '@/features/resources/MetersTab'
import { useBranchTypeNames, useRegionNames } from '@/features/branches/lookups'
import { formatNumber, NO_DATA } from '@/utils/format'
import NotFoundPage from './NotFoundPage'

function GeneralInfo({ branch }: { branch: Branch }) {
  const { user } = useAuth()
  const qc = useQueryClient()
  const regionNames = useRegionNames()
  const typeNames = useBranchTypeNames()
  const photos = useQuery({ queryKey: ['photos', branch.id], queryFn: () => listPhotos(branch.id) })
  const values = useQuery({ queryKey: ['custom-values', branch.id], queryFn: () => getCustomValues(branch.id) })

  const upload = useMutation({
    mutationFn: (file: File) => uploadPhoto(branch.id, file),
    onSuccess: () => {
      message.success('Фото добавлено')
      qc.invalidateQueries({ queryKey: ['photos', branch.id] })
    },
    onError: (e) => message.error(errorMessage(e)),
  })

  return (
    <Flex vertical gap={24}>
      <Descriptions
        bordered
        size="small"
        column={{ xs: 1, md: 2 }}
        items={[
          { key: 'index', label: 'Индекс', children: branch.index },
          { key: 'city', label: 'Город', children: branch.city ?? NO_DATA },
          { key: 'type', label: 'Тип', children: (branch.branch_type_id != null ? typeNames[branch.branch_type_id] : undefined) ?? NO_DATA },
          { key: 'address', label: 'Адрес', children: branch.address, span: 2 },
          { key: 'region', label: 'Регион', children: regionNames[branch.region_id] ?? NO_DATA },
          { key: 'area', label: 'Площадь', children: formatNumber(branch.area, 'м²') },
          { key: 'floors', label: 'Этажность', children: formatNumber(branch.floors) },
          { key: 'hours', label: 'Режим работы', children: branch.work_hours ?? NO_DATA },
          { key: 'resp', label: 'Ответственный', children: branch.responsible_person ?? NO_DATA },
        ]}
      />

      <div>
        <Typography.Title level={5}>Фотографии</Typography.Title>
        {photos.isLoading ? (
          <LoadingBlock />
        ) : photos.isError ? (
          <ErrorBlock error={photos.error} onRetry={() => photos.refetch()} />
        ) : (photos.data ?? []).length === 0 ? (
          <Empty description="Фотографий пока нет" />
        ) : (
          <Image.PreviewGroup>
            <Flex wrap gap={12}>
              {(photos.data ?? []).map((p) => (
                <Image
                  key={p.id}
                  src={p.url}
                  width={160}
                  height={110}
                  style={{ objectFit: 'cover', borderRadius: 6 }}
                  alt={`Фото отделения ${branch.name}`}
                />
              ))}
            </Flex>
          </Image.PreviewGroup>
        )}
        {canEditBranch(user?.role) && (
          <Upload
            accept="image/jpeg,image/png,image/webp"
            showUploadList={false}
            beforeUpload={(file) => {
              if (!file.type.startsWith('image/')) {
                message.error('Можно загружать только изображения')
              } else if (file.size > 5 * 1024 * 1024) {
                message.error('Файл больше 5 МБ')
              } else {
                upload.mutate(file)
              }
              return false
            }}
          >
            <Button icon={<UploadOutlined />} loading={upload.isPending} style={{ marginTop: 12 }}>Добавить фото</Button>
          </Upload>
        )}
      </div>

      <div>
        <Typography.Title level={5}>Дополнительные параметры</Typography.Title>
        {values.isError ? (
          <Alert type="warning" showIcon message="Не удалось загрузить дополнительные параметры" description={errorMessage(values.error)} />
        ) : values.isLoading ? (
          <LoadingBlock />
        ) : (values.data ?? []).length === 0 ? (
          <Typography.Text type="secondary">Для этого отделения дополнительные параметры не настроены.</Typography.Text>
        ) : (
          <DynamicValuesView values={values.data ?? []} />
        )}
      </div>
    </Flex>
  )
}

const Soon = ({ text }: { text: string }) => (
  <Alert type="info" showIcon icon={<InboxOutlined />} message="Раздел подключается" description={text} />
)

export default function BranchCardPage() {
  const { id } = useParams()
  const branchId = Number(id)
  const { user } = useAuth()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [editOpen, setEditOpen] = useState(false)

  const query = useQuery({ queryKey: ['branch', branchId], queryFn: () => getBranch(branchId), enabled: Number.isFinite(branchId) })

  const archive = useMutation({
    mutationFn: () => archiveBranch(branchId),
    onSuccess: () => {
      message.success('Отделение архивировано. История сохранена.')
      qc.invalidateQueries({ queryKey: ['branches'] })
      qc.invalidateQueries({ queryKey: ['branch', branchId] })
    },
    onError: (e) => message.error(errorMessage(e)),
  })

  if (!Number.isFinite(branchId)) return <NotFoundPage />
  if (query.isLoading) return <LoadingBlock />
  if (query.isError) {
    return (
      <div className="page-narrow">
        <Link to="/branches"><Button type="link" icon={<ArrowLeftOutlined />}>К списку отделений</Button></Link>
        <ErrorBlock error={query.error} onRetry={() => query.refetch()} />
      </div>
    )
  }
  const branch = query.data!

  return (
    <div className="page-narrow">
      <Button type="link" icon={<ArrowLeftOutlined />} style={{ paddingLeft: 0 }} onClick={() => navigate('/branches')}>
        К списку отделений
      </Button>
      <PageHeader
        title={branch.name}
        subtitle={branch.address}
        extra={
          <Flex gap={8} wrap align="center">
            {branch.is_archived ? <Tag>В архиве</Tag> : <Tag color="green">Действует</Tag>}
            {canEditBranch(user?.role) && !branch.is_archived && (
              <Button icon={<EditOutlined />} onClick={() => setEditOpen(true)}>Редактировать</Button>
            )}
            {canArchiveBranch(user?.role) && !branch.is_archived && (
              <Button
                danger
                loading={archive.isPending}
                onClick={() =>
                  confirmAction({
                    title: 'Архивировать отделение?',
                    content: 'История показаний и работ сохранится. Отделение исчезнет из рабочих списков.',
                    okText: 'Архивировать',
                    onOk: () => archive.mutateAsync(),
                  })
                }
              >
                Архивировать
              </Button>
            )}
          </Flex>
        }
      />

      <Tabs
        destroyInactiveTabPane
        items={[
          { key: 'general', label: 'Общая информация', children: <GeneralInfo branch={branch} /> },
          {
            key: 'resources',
            label: 'Ресурсы',
            children: (
              <Flex vertical gap={24}>
                <div>
                  <Typography.Title level={5}>Счётчики и показания</Typography.Title>
                  <MetersTab branchId={branch.id} />
                </div>
                <div>
                  <Typography.Title level={5}>История и расход</Typography.Title>
                  <HistoryTab branchId={branch.id} />
                </div>
              </Flex>
            ),
          },
          { key: 'equipment', label: 'Оборудование', children: <EquipmentTable branchId={branch.id} /> },
          { key: 'works', label: 'Работы', children: <WorksPanel branchId={branch.id} /> },
          { key: 'analytics', label: 'Аналитика', children: <BranchAnalytics branchId={branch.id} /> },
          { key: 'recommendations', label: 'Рекомендации', children: <BranchRecommendations branchId={branch.id} /> },
        ]}
      />

      <BranchForm open={editOpen} branch={branch} onClose={() => setEditOpen(false)} />
    </div>
  )
}
