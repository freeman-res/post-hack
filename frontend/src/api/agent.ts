import axios from 'axios'
import { http } from './client'
import { isMock } from '@/config'
import { delay } from './mock'
import type { AgentRequest, AgentResponse } from './types'

/** Модель вызывается только через backend (POST /api/agent/ask), напрямую к Ollama клиент не подключается. */
export async function askAgent(req: AgentRequest): Promise<AgentResponse> {
  if (isMock('agent')) {
    await delay(1200)
    return {
      answer:
        `Демо-ответ помощника на вопрос «${req.question}».\n\nЗа период ${req.date_from} — ${req.date_to} найдено несколько отклонений потребления. ` +
        'Подробности и цифры смотрите в разделах «Аналитика» и «Рекомендации».',
    }
  }
  // Ответ модели может занимать десятки секунд, поэтому таймаут больше обычного.
  const { data } = await http.post<AgentResponse>('/agent/ask', req, { timeout: 120000 })
  return data
}

export function agentErrorMessage(e: unknown): string {
  if (axios.isAxiosError(e)) {
    if (e.code === 'ECONNABORTED') return 'Помощник отвечает слишком долго. Попробуйте задать вопрос короче или повторите позже.'
    if (!e.response) return 'Нет связи с сервером. Проверьте подключение и повторите.'
    switch (e.response.status) {
      case 401: return 'Сессия истекла. Войдите снова.'
      case 403: return 'Помощник недоступен для вашей роли или для выбранных данных.'
      case 422: return 'Запрос не принят: проверьте вопрос и период.'
      case 502: return 'Помощник не получил ответ от модели. Повторите запрос позже.'
      case 503: return 'Помощник сейчас недоступен: модель не запущена или перегружена. Обычная аналитика работает.'
      case 504: return 'Помощник отвечает слишком долго. Повторите запрос позже.'
      default: return `Не удалось получить ответ помощника (код ${e.response.status}).`
    }
  }
  return e instanceof Error ? e.message : 'Неизвестная ошибка помощника'
}
