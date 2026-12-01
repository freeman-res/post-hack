import type { ReactNode } from 'react'
import { Alert, Button, Empty, Spin } from 'antd'
import type { UseQueryResult } from '@tanstack/react-query'
import { errorMessage } from '@/api/client'

export function LoadingBlock({ tip = 'Загрузка…' }: { tip?: string }) {
  return (
    <div style={{ padding: 48, textAlign: 'center' }}>
      <Spin tip={tip}>
        <div style={{ padding: 24 }} />
      </Spin>
    </div>
  )
}

export function EmptyBlock({ text = 'Нет данных за выбранный период', action }: { text?: string; action?: ReactNode }) {
  return (
    <Empty description={text} style={{ padding: 32 }}>
      {action}
    </Empty>
  )
}

export function ErrorBlock({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <Alert
      type="error"
      showIcon
      message="Не удалось загрузить данные"
      description={errorMessage(error)}
      action={onRetry ? <Button size="small" onClick={onRetry}>Повторить</Button> : undefined}
    />
  )
}

/** Единая обработка загрузки / ошибки / пустого результата для любого useQuery. */
export function QueryState<T>({
  query,
  isEmpty,
  children,
}: {
  query: UseQueryResult<T>
  isEmpty?: (data: T) => boolean
  children: (data: T) => ReactNode
}) {
  if (query.isLoading) return <LoadingBlock />
  if (query.isError) return <ErrorBlock error={query.error} onRetry={() => query.refetch()} />
  if (query.data === undefined) return null
  if (isEmpty?.(query.data)) return <EmptyBlock />
  return <>{children(query.data)}</>
}
