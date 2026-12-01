import { useMemo, useState } from 'react'
import { Alert, Button, Drawer, Flex, Form, Input, InputNumber, Select, Spin, Upload, message } from 'antd'
import type { UploadFile } from 'antd'
import { PlusOutlined } from '@ant-design/icons'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { listRegions } from '@/api/branches'
import { createBranch, getCustomValues, listCustomFields, listDictionary, saveCustomValues, updateBranch, uploadPhoto } from '@/api/branchDetails'
import { errorMessage } from '@/api/client'
import type { Branch, BranchInput } from '@/api/types'
import { DynamicFormFields, fromFormValues, toFormValues, valueToField } from './DynamicFields'

interface FormValues {
  index: string
  name: string
  city: string
  address: string
  region_id: number
  branch_type_id?: number
  area?: number
  floors?: number
  work_hours?: string
  responsible_person?: string
  custom?: Record<string, unknown>
}

/** Форма создания и редактирования отделения. branch = null означает создание. */
export function BranchForm({ open, branch, onClose }: { open: boolean; branch?: Branch | null; onClose: () => void }) {
  const [form] = Form.useForm<FormValues>()
  const qc = useQueryClient()
  const [files, setFiles] = useState<UploadFile[]>([])
  const [typeId, setTypeId] = useState<number | undefined>()

  const regions = useQuery({ queryKey: ['regions'], queryFn: listRegions, enabled: open })
  const types = useQuery({ queryKey: ['dict', 'branch_types'], queryFn: () => listDictionary('branch_types'), enabled: open })
  const defs = useQuery({ queryKey: ['custom-fields'], queryFn: listCustomFields, enabled: open && !branch })
  const values = useQuery({
    queryKey: ['custom-values', branch?.id],
    queryFn: () => getCustomValues(branch!.id),
    enabled: open && !!branch,
  })

  // Редактирование: поля и значения даёт backend (он знает, какие поля применимы к отделению).
  // Создание: активные поля для всех отделений и для выбранного типа.
  const fieldList = useMemo(
    () =>
      branch
        ? (values.data ?? []).map(valueToField)
        : (defs.data ?? []).filter((f) => f.branch_type_id == null || f.branch_type_id === typeId),
    [branch, values.data, defs.data, typeId],
  )
  const loading = regions.isLoading || types.isLoading || (branch ? values.isLoading : defs.isLoading)

  const initial = useMemo<Partial<FormValues>>(() => {
    const custom = toFormValues(fieldList, values.data)
    if (!branch) return { custom }
    return {
      index: branch.index,
      name: branch.name,
      city: branch.city,
      address: branch.address,
      region_id: branch.region_id,
      branch_type_id: branch.branch_type_id ?? undefined,
      area: branch.area ?? undefined,
      floors: branch.floors ?? undefined,
      work_hours: branch.work_hours ?? undefined,
      responsible_person: branch.responsible_person ?? undefined,
      custom,
    }
    // Начальные значения считаем один раз при открытии, пока список полей не меняется
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [branch, values.data, defs.data])

  const close = () => {
    form.resetFields()
    setFiles([])
    setTypeId(undefined)
    mutation.reset()
    onClose()
  }

  const mutation = useMutation({
    mutationFn: async (v: FormValues) => {
      const input: BranchInput = {
        index: v.index.trim(),
        name: v.name.trim(),
        city: v.city.trim(),
        address: v.address.trim(),
        region_id: v.region_id,
        branch_type_id: v.branch_type_id,
        area: v.area,
        floors: v.floors,
        work_hours: v.work_hours?.trim() || undefined,
        responsible_person: v.responsible_person?.trim() || undefined,
      }
      const saved = branch ? await updateBranch(branch.id, input) : await createBranch(input)
      const warnings: string[] = []
      if (fieldList.length) {
        try {
          await saveCustomValues(saved.id, fromFormValues(fieldList, v.custom ?? {}))
        } catch (e) {
          warnings.push(`Дополнительные параметры не сохранены: ${errorMessage(e)}`)
        }
      }
      for (const f of files) {
        if (!f.originFileObj) continue
        try {
          await uploadPhoto(saved.id, f.originFileObj)
        } catch (e) {
          warnings.push(`Фото «${f.name}» не загружено: ${errorMessage(e)}`)
        }
      }
      return { warnings }
    },
    onSuccess: ({ warnings }) => {
      message.success(branch ? 'Изменения сохранены' : 'Отделение создано')
      warnings.forEach((w) => message.warning(w, 8))
      for (const k of ['branches', 'branch', 'branch-options', 'branch-names', 'custom-values', 'photos']) qc.invalidateQueries({ queryKey: [k] })
      close()
    },
  })

  return (
    <Drawer
      open={open}
      title={branch ? `Редактирование: ${branch.name}` : 'Новое отделение'}
      width="min(560px, 100vw)"
      onClose={close}
      destroyOnClose
      footer={
        <Flex justify="flex-end" gap={8}>
          <Button onClick={close}>Отмена</Button>
          <Button type="primary" loading={mutation.isPending} disabled={loading} onClick={() => form.submit()}>
            {branch ? 'Сохранить изменения' : 'Создать отделение'}
          </Button>
        </Flex>
      }
    >
      {loading ? (
        <Flex justify="center" style={{ padding: 48 }}><Spin tip="Загрузка…"><div style={{ padding: 24 }} /></Spin></Flex>
      ) : (
        <Form
          key={branch?.id ?? 'new'}
          form={form}
          layout="vertical"
          requiredMark="optional"
          initialValues={initial}
          onValuesChange={(changed) => { if ('branch_type_id' in changed) setTypeId(changed.branch_type_id) }}
          onFinish={(v) => mutation.mutate(v)}
        >
          {mutation.isError && <Alert type="error" showIcon style={{ marginBottom: 16 }} message={errorMessage(mutation.error)} />}
          {!branch && defs.isError && (
            <Alert type="warning" showIcon style={{ marginBottom: 16 }} message="Дополнительные параметры недоступны" description="Основные данные отделения сохранить можно." />
          )}

          <Form.Item
            label="Почтовый индекс"
            name="index"
            rules={[{ required: true, message: 'Введите индекс' }, { pattern: /^\d{6}$/, message: 'Индекс состоит из 6 цифр' }]}
          >
            <Input maxLength={6} inputMode="numeric" />
          </Form.Item>
          <Form.Item label="Название" name="name" rules={[{ required: true, whitespace: true, message: 'Введите название' }]}>
            <Input maxLength={150} />
          </Form.Item>
          <Form.Item label="Город" name="city" rules={[{ required: true, whitespace: true, message: 'Введите город' }]}>
            <Input maxLength={100} />
          </Form.Item>
          <Form.Item label="Адрес" name="address" rules={[{ required: true, whitespace: true, message: 'Введите адрес' }]}>
            <Input maxLength={255} />
          </Form.Item>
          <Form.Item label="Регион" name="region_id" rules={[{ required: true, message: 'Выберите регион' }]}>
            <Select
              placeholder="Выберите регион"
              showSearch
              optionFilterProp="label"
              options={(regions.data ?? []).map((r) => ({ value: r.id, label: r.name }))}
            />
          </Form.Item>
          <Form.Item label="Тип отделения" name="branch_type_id">
            <Select placeholder="Выберите тип" allowClear options={(types.data ?? []).map((t) => ({ value: t.id, label: t.name }))} />
          </Form.Item>
          <Flex gap={12}>
            <Form.Item label="Площадь, м²" name="area" style={{ flex: 1 }} rules={[{ type: 'number', min: 1, message: 'Площадь больше 0' }]}>
              <InputNumber style={{ width: '100%' }} decimalSeparator="," />
            </Form.Item>
            <Form.Item label="Этажность" name="floors" style={{ flex: 1 }} rules={[{ type: 'integer', min: 1, message: 'Целое число от 1' }]}>
              <InputNumber style={{ width: '100%' }} precision={0} />
            </Form.Item>
          </Flex>
          <Form.Item label="Режим работы" name="work_hours">
            <Input placeholder="Например, пн–пт 8:00–20:00" maxLength={120} />
          </Form.Item>
          <Form.Item label="Ответственный" name="responsible_person">
            <Input maxLength={150} />
          </Form.Item>

          {fieldList.length > 0 && <DynamicFormFields fields={fieldList} />}

          {!branch && (
            <Form.Item label="Фотографии (JPEG, PNG или WebP, до 5 МБ каждая)">
              <Upload
                listType="picture-card"
                multiple
                accept="image/jpeg,image/png,image/webp"
                fileList={files}
                beforeUpload={(file) => {
                  if (!file.type.startsWith('image/')) {
                    message.error('Можно загружать только изображения')
                    return Upload.LIST_IGNORE
                  }
                  if (file.size > 5 * 1024 * 1024) {
                    message.error(`Файл «${file.name}» больше 5 МБ`)
                    return Upload.LIST_IGNORE
                  }
                  return false
                }}
                onChange={({ fileList }) => setFiles(fileList)}
              >
                <div>
                  <PlusOutlined />
                  <div style={{ marginTop: 8 }}>Добавить</div>
                </div>
              </Upload>
            </Form.Item>
          )}
        </Form>
      )}
    </Drawer>
  )
}
