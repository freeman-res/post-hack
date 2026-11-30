import { useState } from 'react'
import { Alert, Button, Card, Col, Flex, Row, Statistic, Table, Typography, Upload } from 'antd'
import { DownloadOutlined, InboxOutlined } from '@ant-design/icons'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { importReadings } from '@/api/resources'
import { errorMessage } from '@/api/client'
import { downloadBlob } from '@/utils/download'

const TEMPLATE = 'serial_number,reading_date,value\nЭЛ-10,2026-11-01,12400\nВД-12,2026-11-01,842\n'
const MAX_MB = 10

export function ImportTab() {
  const qc = useQueryClient()
  const [file, setFile] = useState<File | null>(null)
  const [sizeError, setSizeError] = useState<string | null>(null)

  const mutation = useMutation({
    mutationFn: importReadings,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['meters'] })
      qc.invalidateQueries({ queryKey: ['an-consumption'] })
    },
  })
  const result = mutation.data

  // Ошибки строк приходят объектами произвольной формы: колонки строим по их ключам.
  const errorKeys = Array.from(new Set((result?.errors ?? []).flatMap((e) => Object.keys(e))))

  return (
    <Flex vertical gap={16}>
      <Alert
        type="info"
        showIcon
        message="Формат файла"
        description="CSV или XLSX с колонками serial_number (серийный номер счётчика), reading_date (дата показания) и value (показание). Расход и стоимость рассчитает сервер."
      />
      <Flex gap={12} wrap>
        <Button icon={<DownloadOutlined />} onClick={() => downloadBlob(new Blob(['\uFEFF' + TEMPLATE], { type: 'text/csv;charset=utf-8' }), 'readings_template.csv')}>
          Скачать шаблон
        </Button>
      </Flex>

      <Upload.Dragger
        accept=".csv,.xlsx"
        maxCount={1}
        fileList={file ? [{ uid: '1', name: file.name, status: 'done' }] : []}
        beforeUpload={(f) => {
          if (f.size > MAX_MB * 1024 * 1024) {
            setSizeError(`Файл больше ${MAX_MB} МБ`)
            return Upload.LIST_IGNORE
          }
          setSizeError(null)
          mutation.reset()
          setFile(f)
          return false
        }}
        onRemove={() => { setFile(null); mutation.reset() }}
      >
        <p className="ant-upload-drag-icon"><InboxOutlined /></p>
        <p className="ant-upload-text">Перетащите файл сюда или нажмите для выбора</p>
        <p className="ant-upload-hint">CSV или XLSX, до {MAX_MB} МБ</p>
      </Upload.Dragger>
      {sizeError && <Alert type="error" showIcon message={sizeError} />}

      <Button type="primary" disabled={!file} loading={mutation.isPending} onClick={() => file && mutation.mutate(file)} style={{ width: 'fit-content' }}>
        Загрузить показания
      </Button>

      {mutation.isError && <Alert type="error" showIcon message="Не удалось загрузить файл" description={errorMessage(mutation.error)} />}

      {result && (
        <Card title="Результат импорта">
          <Row gutter={[16, 16]}>
            <Col xs={8}><Statistic title="Всего строк" value={result.total_rows} /></Col>
            <Col xs={8}><Statistic title="Успешно" value={result.success_count} valueStyle={{ color: '#237804' }} /></Col>
            <Col xs={8}><Statistic title="С ошибками" value={result.error_count} valueStyle={{ color: result.error_count ? '#cf1322' : undefined }} /></Col>
          </Row>
          {result.error_count > 0 && (
            <>
              <Typography.Title level={5} style={{ marginTop: 16 }}>Ошибки по строкам</Typography.Title>
              <Table
                size="small"
                rowKey={(_, i) => String(i)}
                dataSource={result.errors}
                pagination={{ pageSize: 10 }}
                scroll={{ x: 500 }}
                columns={
                  errorKeys.length
                    ? errorKeys.map((k) => ({
                        title: k,
                        dataIndex: k,
                        render: (v: unknown) => (typeof v === 'object' && v !== null ? JSON.stringify(v) : String(v ?? '')),
                      }))
                    : [{ title: 'Ошибка', render: (_: unknown, e: Record<string, unknown>) => JSON.stringify(e) }]
                }
              />
            </>
          )}
        </Card>
      )}
    </Flex>
  )
}
