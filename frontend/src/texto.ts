import type { Paciente, TipoRegistro } from './tipos'

export function normalizar(texto: string): string {
  return texto.toLowerCase().replace(/\s+/g, ' ').trim()
}

export interface Parte {
  texto: string
  marcado: boolean
}

function escapar(palavra: string): string {
  return palavra.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

export function marcar(texto: string, trechos: string[]): Parte[] {
  const faixas: [number, number][] = []
  for (const trecho of trechos) {
    const palavras = normalizar(trecho).split(' ').filter(Boolean)
    if (!palavras.length) continue
    const busca = new RegExp(palavras.map(escapar).join('\\s+'), 'gi')
    for (const achado of texto.matchAll(busca)) {
      faixas.push([achado.index, achado.index + achado[0].length])
    }
  }
  if (!faixas.length) return [{ texto, marcado: false }]
  faixas.sort((a, b) => a[0] - b[0])
  const partes: Parte[] = []
  let cursor = 0
  for (const [ini, fim] of faixas) {
    if (fim <= cursor) continue
    const de = Math.max(ini, cursor)
    if (de > cursor) partes.push({ texto: texto.slice(cursor, de), marcado: false })
    partes.push({ texto: texto.slice(de, fim), marcado: true })
    cursor = fim
  }
  if (cursor < texto.length) partes.push({ texto: texto.slice(cursor), marcado: false })
  return partes
}

export const NOME_TIPO: Record<TipoRegistro, string> = {
  evolucao: 'Evolução médica',
  enfermagem: 'Enfermagem',
  prescricao: 'Prescrição',
  exame: 'Exame',
  nutricao: 'Nutrição',
  passagem: 'Passagem de plantão',
}

export function nomeLeito(pacienteId: string, pacientes: Paciente[] = []): string {
  const p = pacientes.find((x) => x.id === pacienteId)
  if (p) return `Leito ${p.leito}`
  const n = pacienteId.match(/\d+/)
  return n ? `Leito ${n[0]}` : pacienteId
}

export function primeiroNome(nome: string): string {
  return nome.replace(/^Enf\.\s*/, '').split(' ')[0]
}
