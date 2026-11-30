import { http } from './client'
import { isMock } from '@/config'
import { delay, MOCK_BRANCHES } from './mock'
import { filenameFromDisposition } from '@/utils/download'

export type ExportFormat = 'xlsx' | 'csv'

/** GET /export/branches?format=xlsx|csv&region_id= : бинарный файл. Других фильтров backend не принимает. */
export async function exportBranches(format: ExportFormat, regionId?: number): Promise<{ blob: Blob; filename: string }> {
  if (isMock('branches')) {
    await delay(400)
    const rows = MOCK_BRANCHES.filter((b) => !regionId || b.region_id === regionId)
    const csv = ['index,name,address,region_id,area,is_archived', ...rows.map((b) => [b.index, b.name, b.address, b.region_id, b.area ?? '', b.is_archived].join(','))].join('\n')
    return { blob: new Blob(['\uFEFF' + csv], { type: 'text/csv;charset=utf-8' }), filename: 'branches.csv' }
  }
  const res = await http.get<Blob>('/export/branches', { params: { format, region_id: regionId }, responseType: 'blob' })
  return { blob: res.data, filename: filenameFromDisposition(res.headers['content-disposition']) ?? `branches.${format}` }
}
