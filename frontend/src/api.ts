const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export interface ChatResponse {
  reply: string
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json() as Promise<T>
}

export function health(): Promise<{ status: string }> {
  return request('/health')
}

export function chat(message: string): Promise<ChatResponse> {
  return request('/chat', { method: 'POST', body: JSON.stringify({ message }) })
}
