import { Modal } from 'antd'

/** Единое подтверждение опасных действий (архивирование, удаление). */
export function confirmAction(opts: { title: string; content?: string; okText?: string; onOk: () => Promise<unknown> | void }) {
  Modal.confirm({
    title: opts.title,
    content: opts.content,
    okText: opts.okText ?? 'Подтвердить',
    cancelText: 'Отмена',
    onOk: opts.onOk,
  })
}
