// dono: B
import { useCallback, useRef, useState } from 'react'
import { gerarSintese, rodarAgente } from './api'

export const AGENTES = ['clinico', 'enfermagem', 'farmacia', 'nutricao']

export const INFO_AGENTES = {
  clinico: { nome: 'Clínico', icone: '🩺' },
  enfermagem: { nome: 'Enfermagem', icone: '🛏️' },
  farmacia: { nome: 'Farmácia', icone: '💊' },
  nutricao: { nome: 'Nutrição', icone: '🥗' },
}

const ORDEM_GRAVIDADE = { alta: 0, media: 1, baixa: 2 }

const estadosIniciais = () =>
  Object.fromEntries(AGENTES.map((a) => [a, { status: 'nao_revisado', total: 0 }]))

export const resolvido = (alerta) => alerta.status === 'resolvido'

function ordenar(alertas) {
  return [...alertas].sort(
    (a, b) =>
      resolvido(a) - resolvido(b) ||
      ORDEM_GRAVIDADE[a.gravidade] - ORDEM_GRAVIDADE[b.gravidade] ||
      b.agentes.length - a.agentes.length,
  )
}

function achadosComoAlertas(achados) {
  return achados.map((a) => ({
    id: a.id,
    titulo: a.titulo,
    gravidade: a.gravidade,
    agentes: [a.agente],
    achado_ids: [a.id],
    fontes: a.fontes,
    status: 'ativo',
    resolvido_em: null,
  }))
}

export function useRevisao(pacienteId) {
  const [estados, setEstados] = useState(estadosIniciais)
  const [alertas, setAlertas] = useState([])
  const [nota, setNota] = useState(null)
  const [revisando, setRevisando] = useState(false)
  const [pacienteAtual, setPacienteAtual] = useState(pacienteId)
  const achados = useRef({})
  const anteriores = useRef(null)
  const ultimos = useRef(null)

  if (pacienteAtual !== pacienteId) {
    setPacienteAtual(pacienteId)
    setEstados(estadosIniciais())
    setAlertas([])
    setNota(null)
  }

  const atualizar = (agente, estado) => setEstados((e) => ({ ...e, [agente]: estado }))

  const revisarAgente = useCallback(
    async (agente) => {
      atualizar(agente, { status: 'lendo', total: 0 })
      try {
        const r = await rodarAgente(pacienteId, agente)
        achados.current[agente] = r.achados
        atualizar(agente, { status: 'concluido', total: r.achados.length })
      } catch {
        delete achados.current[agente]
        atualizar(agente, { status: 'erro', total: 0 })
      }
    },
    [pacienteId],
  )

  const sintetizar = useCallback(async () => {
    const todos = Object.values(achados.current).flat()
    try {
      const r = await gerarSintese(pacienteId, todos, anteriores.current)
      setAlertas(ordenar(r.alertas))
      setNota(r.nota)
      ultimos.current = { pacienteId, alertas: r.alertas.filter((a) => !resolvido(a)) }
    } catch {
      setAlertas(ordenar(achadosComoAlertas(todos)))
    }
  }, [pacienteId])

  const rodar = useCallback(async () => {
    if (!pacienteId || revisando) return
    setRevisando(true)
    achados.current = {}
    anteriores.current = ultimos.current?.pacienteId === pacienteId ? ultimos.current.alertas : null
    try {
      await Promise.allSettled(AGENTES.map(revisarAgente))
      if (Object.keys(achados.current).length) await sintetizar()
    } finally {
      setRevisando(false)
    }
  }, [pacienteId, revisando, revisarAgente, sintetizar])

  const tentarDeNovo = useCallback(
    async (agente) => {
      if (revisando) return
      setRevisando(true)
      try {
        await revisarAgente(agente)
        if (achados.current[agente]) await sintetizar()
      } finally {
        setRevisando(false)
      }
    },
    [revisando, revisarAgente, sintetizar],
  )

  return { estados, alertas, nota, revisando, rodar, tentarDeNovo }
}
