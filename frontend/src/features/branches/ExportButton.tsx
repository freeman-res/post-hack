import { useState } from 'react'
import { Button, Dropdown, message } from 'antd'
import { DownloadOutlined } from '@ant-design/icons'
import { exportBranches, type ExportFormat } from '@/api/exports'
import { errorMessage } from '@/api/client'
import { useScope } from '@/auth/ScopeContext'
import { downloadBlob } from '@/utils/download'

/** Экспорт реестра отделений. Backend принимает только формат и регион (берётся из верхней панели). */
export function ExportButton() {
  const { regionId } = useScope()
  const [busy, setBusy] = useState(false)

  const run = async (format: ExportFormat) => {
    setBusy(true)
    try {
      const { blob, filename } = await exportBranches(format, regionId)
      downloadBlob(blob, filename)
    } catch (e) {
      message.error(`Не удалось выгрузить файл: ${errorMessage(e)}`)
    } finally {
      setBusy(false)
    }
  }

  return (
    <Dropdown
      trigger={['click']}
      menu={{
        items: [
          { key: 'xlsx', label: 'Excel (XLSX)', onClick: () => run('xlsx') },
          { key: 'csv', label: 'CSV', onClick: () => run('csv') },
        ],
      }}
    >
      <Button icon={<DownloadOutlined />} loading={busy}>Экспорт{regionId ? ' (выбранный регион)' : ''}</Button>
    </Dropdown>
  )
}
