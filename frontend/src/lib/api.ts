import type { CollectionResult } from '@/types'

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? '/api/v1'

export class ApiError extends Error {
  constructor(message: string, public status: number, public code?: string) {
    super(message)
    this.name = 'ApiError'
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { Accept: 'application/json', ...init?.headers },
  })
  if (!response.ok) {
    let message = `Não foi possível concluir a solicitação (${response.status}).`
    let code: string | undefined
    try {
      const body = await response.json() as { detail?: string; code?: string }
      if (body.detail) message = body.detail
      code = body.code
    } catch { /* resposta sem corpo JSON */ }
    throw new ApiError(message, response.status, code)
  }
  return response.json() as Promise<T>
}

export function runCollection(source: string, token: string): Promise<CollectionResult> {
  const query = source === 'inmet' ? '?product=stations' : ''
  return api<CollectionResult>(`/admin/collections/${source}/run${query}`, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}` },
  })
}

export function collectionLogs(token: string): Promise<Array<Record<string, unknown>>> {
  return api<Array<Record<string, unknown>>>('/admin/collections', {
    headers: { Authorization: `Bearer ${token}` },
  })
}

export async function downloadFile(path: string, filename: string): Promise<void> {
  const response = await fetch(`${API_BASE}${path}`)
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null
    throw new ApiError(body?.detail ?? 'A exportação não está disponível.', response.status)
  }
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}

export const formatNumber = (value: number | null | undefined) =>
  value == null ? 'Não disponível' : new Intl.NumberFormat('pt-BR').format(value)

export const formatDate = (value: string | null | undefined) => {
  if (!value) return 'Não registrada'
  return new Intl.DateTimeFormat('pt-BR', { dateStyle: 'medium', timeStyle: 'short' }).format(new Date(value))
}
