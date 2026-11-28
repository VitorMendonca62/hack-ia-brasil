import type {
  Enfermeiro,
  NovoRegistro,
  Paciente,
  Passagem,
  PedidoVoz,
  Prontuario,
  Registro,
  RespostaVoz,
} from './tipos'

const API_URL = (import.meta.env.VITE_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '')

export interface ChatResponse {
  reply: string
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const json = typeof init?.body === 'string'
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      'ngrok-skip-browser-warning': '1',
      ...(json ? { 'Content-Type': 'application/json' } : {}),
    },
  })
  if (!res.ok) {
    const erro = await res.json().catch(() => null)
    throw new Error(erro?.detail ?? `HTTP ${res.status}`)
  }
  return res.json() as Promise<T>
}

function post<T>(path: string, body?: unknown): Promise<T> {
  return request(path, { method: 'POST', body: JSON.stringify(body ?? {}) })
}

export function health(): Promise<{ status: string }> {
  return request('/health')
}

export function chat(message: string): Promise<ChatResponse> {
  return post('/chat', { message })
}

export function listarPacientes(): Promise<Paciente[]> {
  return request('/pacientes')
}

export function buscarProntuario(pacienteId: string): Promise<Prontuario> {
  return request(`/pacientes/${pacienteId}/prontuario`)
}

export function criarRegistro(pacienteId: string, registro: NovoRegistro): Promise<Registro> {
  return post(`/pacientes/${pacienteId}/registros`, registro)
}

export function assinarRegistro(
  pacienteId: string,
  registroId: string,
  enfermeiroId: string,
): Promise<Registro> {
  return post(`/pacientes/${pacienteId}/registros/${registroId}/assinar`, {
    enfermeiro_id: enfermeiroId,
  })
}

export function falar(arquivo: Blob, pedido: PedidoVoz, nome = 'fala.webm'): Promise<RespostaVoz> {
  const form = new FormData()
  form.append('arquivo', arquivo, nome)
  form.append('enfermeiro_id', pedido.enfermeiro_id)
  if (pedido.paciente_id) form.append('paciente_id', pedido.paciente_id)
  if (pedido.modo) form.append('modo', pedido.modo)
  return request('/voz', { method: 'POST', body: form })
}

export function falarTexto(texto: string, pedido: PedidoVoz): Promise<RespostaVoz> {
  return post('/voz/texto', { texto, ...pedido })
}

export function listarEnfermeiros(): Promise<Enfermeiro[]> {
  return request('/enfermeiros')
}

export function passagensPara(enfermeiroId: string): Promise<Passagem[]> {
  return request(`/enfermeiros/${enfermeiroId}/passagens`)
}

export function buscarPassagem(passagemId: string): Promise<Passagem> {
  return request(`/passagens/${passagemId}`)
}

export function darCiente(passagemId: string, sinteseReceptor: string): Promise<Passagem> {
  return post(`/passagens/${passagemId}/ciente`, { sintese_receptor: sinteseReceptor })
}
