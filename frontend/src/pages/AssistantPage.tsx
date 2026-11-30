import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import { Alert, Button, Card, DatePicker, Flex, Input, Spin, Tag, Typography } from 'antd'
import { ClearOutlined, SendOutlined } from '@ant-design/icons'
import dayjs, { type Dayjs } from 'dayjs'
import { agentErrorMessage, askAgent } from '@/api/agent'
import type { AgentRequest } from '@/api/types'
import { PageHeader } from '@/components/PageHeader'

interface Msg {
  id: number
  role: 'user' | 'assistant' | 'error'
  text: string
  request?: AgentRequest // для кнопки «Повторить»
  note?: string // модель и предупреждение об усечении данных
}

const SUGGESTIONS = ['Сколько аномалий за период?', 'Какие отделения превышают норму потребления?', 'Где можно сэкономить больше всего?']
const MAX_LEN = 1000

export default function AssistantPage() {
  const [msgs, setMsgs] = useState<Msg[]>([])
  const [question, setQuestion] = useState('')
  const [range, setRange] = useState<[Dayjs, Dayjs]>([dayjs().startOf('year'), dayjs()])
  const [loading, setLoading] = useState(false)
  const nextId = useRef(1)
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [msgs, loading])

  const send = async (req: AgentRequest, showQuestion: boolean) => {
    if (showQuestion) setMsgs((m) => [...m, { id: nextId.current++, role: 'user', text: req.question }])
    setLoading(true)
    try {
      const res = await askAgent(req)
      const cut = Object.values(res.truncated ?? {}).some(Boolean)
      const note = [res.model && `Модель: ${res.model}`, cut && 'Часть данных не поместилась в запрос к модели, ответ может быть неполным']
        .filter(Boolean)
        .join('. ')
      setMsgs((m) => [...m, { id: nextId.current++, role: 'assistant', text: res.answer, note: note || undefined }])
    } catch (e) {
      setMsgs((m) => [...m, { id: nextId.current++, role: 'error', text: agentErrorMessage(e), request: req }])
    } finally {
      setLoading(false)
    }
  }

  const submit = () => {
    const text = question.trim()
    if (!text || loading) return
    setQuestion('')
    void send({ question: text, date_from: range[0].format('YYYY-MM-DD'), date_to: range[1].format('YYYY-MM-DD') }, true)
  }

  const retry = (msg: Msg) => {
    if (!msg.request || loading) return
    setMsgs((m) => m.filter((x) => x.id !== msg.id))
    void send(msg.request, false)
  }

  return (
    <div className="page-narrow" style={{ maxWidth: 900 }}>
      <PageHeader
        title="Помощник"
        subtitle="Вопросы по данным аналитики за выбранный период"
        extra={<Button icon={<ClearOutlined />} disabled={!msgs.length || loading} onClick={() => setMsgs([])}>Очистить диалог</Button>}
      />
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="Ответы формирует ИИ по данным аналитики. Точные цифры проверяйте в разделах «Аналитика» и «Рекомендации»."
      />

      <Card styles={{ body: { padding: 16 } }}>
        <div role="log" aria-live="polite" style={{ minHeight: 220, maxHeight: '50vh', overflowY: 'auto', marginBottom: 16 }}>
          {msgs.length === 0 && !loading && (
            <Flex vertical gap={8} align="flex-start">
              <Typography.Text type="secondary">Задайте вопрос или выберите пример:</Typography.Text>
              <Flex gap={8} wrap>
                {SUGGESTIONS.map((s) => (
                  <Tag key={s} color="blue" style={{ cursor: 'pointer', padding: '4px 10px' }} onClick={() => setQuestion(s)}>{s}</Tag>
                ))}
              </Flex>
            </Flex>
          )}
          <Flex vertical gap={12}>
            {msgs.map((m) =>
              m.role === 'error' ? (
                <Alert
                  key={m.id}
                  type="error"
                  showIcon
                  message={m.text}
                  description={<Link to="/analytics">Обычная аналитика работает без помощника</Link>}
                  action={<Button size="small" onClick={() => retry(m)} disabled={loading}>Повторить</Button>}
                />
              ) : (
                <Flex key={m.id} justify={m.role === 'user' ? 'flex-end' : 'flex-start'}>
                  <div
                    style={{
                      maxWidth: '85%',
                      padding: '10px 14px',
                      borderRadius: 10,
                      background: m.role === 'user' ? '#e6efff' : '#fff',
                      border: m.role === 'user' ? '1px solid #c5d9fb' : '1px solid #e3e8f0',
                    }}
                  >
                    <Typography.Text type="secondary" style={{ fontSize: 12 }}>{m.role === 'user' ? 'Вы' : 'Помощник'}</Typography.Text>
                    <Typography.Paragraph style={{ whiteSpace: 'pre-wrap', margin: 0 }}>{m.text}</Typography.Paragraph>
                    {m.note && <Typography.Text type="secondary" style={{ fontSize: 12 }}>{m.note}</Typography.Text>}
                  </div>
                </Flex>
              ),
            )}
            {loading && (
              <Flex align="center" gap={8}>
                <Spin size="small" />
                <Typography.Text type="secondary">Помощник готовит ответ, это может занять до минуты…</Typography.Text>
              </Flex>
            )}
          </Flex>
          <div ref={endRef} />
        </div>

        <Flex vertical gap={12}>
          <Flex gap={8} wrap align="center">
            <label htmlFor="period" style={{ fontWeight: 500 }}>Период:</label>
            <DatePicker.RangePicker
              id={{ start: 'period' }}
              allowClear={false}
              format="DD.MM.YYYY"
              value={range}
              onChange={(v) => v?.[0] && v[1] && setRange([v[0], v[1]])}
            />
          </Flex>
          <Input.TextArea
            aria-label="Вопрос помощнику"
            placeholder="Например: сколько аномалий за период?"
            value={question}
            maxLength={MAX_LEN}
            showCount
            autoSize={{ minRows: 2, maxRows: 6 }}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
                e.preventDefault()
                submit()
              }
            }}
          />
          <Flex justify="space-between" align="center" wrap gap={8}>
            <Typography.Text type="secondary" style={{ fontSize: 12 }}>Ctrl + Enter: отправить</Typography.Text>
            <Button type="primary" icon={<SendOutlined />} loading={loading} disabled={!question.trim()} onClick={submit}>Отправить</Button>
          </Flex>
        </Flex>
      </Card>
    </div>
  )
}
