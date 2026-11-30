import type { ReactNode } from 'react'
import {
  AppstoreOutlined, BankOutlined, BookOutlined, BulbOutlined, DashboardOutlined,
  LineChartOutlined, RobotOutlined, TeamOutlined, ThunderboltOutlined, ToolOutlined,
} from '@ant-design/icons'
import type { Role } from '@/api/types'
import DashboardPage from '@/pages/DashboardPage'
import BranchesPage from '@/pages/BranchesPage'
import AnalyticsPage from '@/pages/AnalyticsPage'
import AssistantPage from '@/pages/AssistantPage'
import MaintenancePage from '@/features/maintenance/MaintenancePage'
import EquipmentPage from '@/features/maintenance/EquipmentPage'
import DictionariesPage from '@/features/dictionaries/DictionariesPage'
import BranchCardPage from '@/pages/BranchCardPage'
import RecommendationsPage from '@/pages/RecommendationsPage'
import UsersPage from '@/pages/UsersPage'
import ResourcesPage from '@/pages/ResourcesPage'

export interface AppRoute {
  path: string // без ведущего «/»
  label: string
  icon?: ReactNode
  roles: Role[]
  element: ReactNode
  inMenu?: boolean // по умолчанию true
}

const ALL: Role[] = ['employee', 'branch_head', 'maintenance', 'regional_manager', 'admin']
const MANAGERS: Role[] = ['branch_head', 'regional_manager', 'admin']

// Единая точка подключения страниц: из неё строятся и маршруты, и боковое меню (по ролям).
// Эксплуатация, оборудование и справочники лежат в src/features.
export const appRoutes: AppRoute[] = [
  { path: 'dashboard', label: 'Обзор', icon: <DashboardOutlined />, roles: ['branch_head', 'maintenance', 'regional_manager', 'admin'], element: <DashboardPage /> },
  { path: 'branches', label: 'Отделения', icon: <BankOutlined />, roles: ALL, element: <BranchesPage /> },
  { path: 'branches/:id', label: 'Карточка отделения', roles: ALL, inMenu: false, element: <BranchCardPage /> },
  { path: 'resources', label: 'Ресурсы и показания', icon: <ThunderboltOutlined />, roles: ALL, element: <ResourcesPage /> },
  { path: 'analytics', label: 'Аналитика', icon: <LineChartOutlined />, roles: MANAGERS, element: <AnalyticsPage /> },
  { path: 'recommendations', label: 'Рекомендации', icon: <BulbOutlined />, roles: MANAGERS, element: <RecommendationsPage /> },
  { path: 'assistant', label: 'Помощник', icon: <RobotOutlined />, roles: ALL, element: <AssistantPage /> },
  { path: 'maintenance', label: 'Эксплуатация', icon: <ToolOutlined />, roles: ['branch_head', 'maintenance', 'regional_manager', 'admin'], element: <MaintenancePage /> },
  { path: 'equipment', label: 'Оборудование', icon: <AppstoreOutlined />, roles: ALL, element: <EquipmentPage /> },
  { path: 'dictionaries', label: 'Справочники', icon: <BookOutlined />, roles: ['admin'], element: <DictionariesPage /> },
  { path: 'users', label: 'Пользователи', icon: <TeamOutlined />, roles: ['admin'], element: <UsersPage /> },
]
