import { Alert, Tabs } from 'antd'
import { useAuth } from '@/auth/AuthContext'
import { useScope } from '@/auth/ScopeContext'
import { canEnterAttendance, canImport, canViewTariffs } from '@/auth/permissions'
import { PageHeader } from '@/components/PageHeader'
import { AttendanceTab } from '@/features/resources/AttendanceTab'
import { HistoryTab } from '@/features/resources/HistoryTab'
import { ImportTab } from '@/features/resources/ImportTab'
import { MetersTab } from '@/features/resources/MetersTab'
import { TariffsTab } from '@/features/resources/TariffsTab'

export default function ResourcesPage() {
  const { user } = useAuth()
  const { branchId } = useScope()
  // Отделение берём из верхней панели, иначе из профиля пользователя
  const branch = branchId ?? user?.branch_id ?? undefined
  const needBranch = (render: (id: number) => JSX.Element) =>
    branch ? render(branch) : <Alert type="info" showIcon message="Выберите отделение в верхней панели." />

  const items = [
    { key: 'meters', label: 'Счётчики и показания', children: needBranch((id) => <MetersTab branchId={id} />) },
    { key: 'history', label: 'История и расход', children: needBranch((id) => <HistoryTab branchId={id} />) },
    ...(canViewTariffs(user?.role) ? [{ key: 'tariffs', label: 'Тарифы', children: <TariffsTab /> }] : []),
    ...(canEnterAttendance(user?.role) ? [{ key: 'attendance', label: 'Посещаемость', children: needBranch((id) => <AttendanceTab branchId={id} />) }] : []),
    ...(canImport(user?.role) ? [{ key: 'import', label: 'Импорт показаний', children: <ImportTab /> }] : []),
  ]

  return (
    <div className="page-narrow">
      <PageHeader title="Ресурсы и показания" subtitle="Счётчики, ввод показаний, история потребления, тарифы и импорт" />
      <Tabs destroyInactiveTabPane items={items} />
    </div>
  )
}
