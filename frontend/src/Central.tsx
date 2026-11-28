import { useEffect, useRef, useState } from 'react'
import { buscarProntuario } from './api'
import type { Fonte, Paciente, Registro } from './tipos'

interface Props {
  pacientes: Paciente[]
  pacienteId: string
  onTrocar: (id: string) => void
  fontes: Fonte[]
  versao: number
}

const ROTULOS: Record<string, string> = {
  evolucao: 'Evolução médica',
  enfermagem: 'Enfermagem',
  prescricao: 'Prescrição',
  exame: 'Exame',
  nutricao: 'Nutrição',
  passagem: 'Passagem de plantão',
}

const GRAVIDADE: Record<string, string> = { estavel: 'estável', atencao: 'atenção', instavel: 'instável' }

function normalizar(texto: string) {
  return texto.split(/\s+/).join(' ').toLowerCase()
}

function marcar(texto: string, trechos: string[]) {
  const alvo = trechos.map(normalizar).find((t) => t && normalizar(texto).includes(t))
  if (!alvo) return texto
  const plano = texto.split(/\s+/).join(' ')
  const i = plano.toLowerCase().indexOf(alvo)
  return (
    <>
      {plano.slice(0, i)}
      <mark>{plano.slice(i, i + alvo.length)}</mark>
      {plano.slice(i + alvo.length)}
    </>
  )
}

export default function Central({ pacientes, pacienteId, onTrocar, fontes, versao }: Props) {
  const [registros, setRegistros] = useState<Registro[]>([])
  const [erro, setErro] = useState('')
  const lista = useRef<HTMLDivElement>(null)

  useEffect(() => {
    buscarProntuario(pacienteId)
      .then((p) => {
        setRegistros(p.registros)
        setErro('')
      })
      .catch((e: Error) => setErro(e.message))
  }, [pacienteId, versao])

  const citados = new Set(fontes.map((f) => f.registro_id))

  useEffect(() => {
    lista.current?.scrollTo({ top: 0, behavior: 'smooth' })
  }, [versao, pacienteId])

  useEffect(() => {
    if (citados.size === 0) return
    const caixa = lista.current
    const alvo = caixa?.querySelector<HTMLElement>('.m-registro.m-aceso')
    if (caixa && alvo) caixa.scrollTo({ top: alvo.offsetTop - 60, behavior: 'smooth' })
  })

  const paciente = pacientes.find((p) => p.id === pacienteId)
  const ordenados = [...registros].sort((a, b) => b.dia - a.dia || b.hora.localeCompare(a.hora))

  return (
    <section className="m-central">
      <header className="m-central-topo">
        <div>
          <strong>Central · Prontuário</strong>
          {paciente && (
            <span>
              {paciente.nome}, {paciente.idade} anos · {paciente.motivo_internacao} · dia {paciente.dia_internacao}
            </span>
          )}
        </div>
        <div className="m-abas">
          {pacientes.map((p) => (
            <button key={p.id} className={p.id === pacienteId ? 'm-aba m-ativa' : 'm-aba'} onClick={() => onTrocar(p.id)}>
              Leito {p.leito}
            </button>
          ))}
        </div>
      </header>
      {erro && <p className="m-balao m-erro">{erro}</p>}
      <div className="m-linha-do-tempo" ref={lista}>
        {ordenados.map((r) => {
          const trechos = fontes.filter((f) => f.registro_id === r.id).map((f) => f.trecho)
          return (
            <article key={r.id} className={`m-registro m-${r.tipo} ${citados.has(r.id) ? 'm-aceso' : ''} ${r.status ? `m-${r.status}` : ''}`}>
              <div className="m-registro-topo">
                <span className="m-tag">{r.id}</span>
                <span>{ROTULOS[r.tipo]}</span>
                <span className="m-quando">
                  Dia {r.dia} · {r.hora}
                </span>
                {r.status === 'rascunho' && <span className="m-selo">rascunho</span>}
                {r.status === 'assinado' && <span className="m-selo m-ok">assinado</span>}
              </div>
              <div className="m-registro-texto">{marcar(r.texto, trechos)}</div>
              {r.nota && (
                <div className="m-registro-nota">
                  <strong>I-PASS · {GRAVIDADE[r.nota.gravidade_geral]}</strong>
                  <ul>
                    {[...r.nota.pontos, ...r.nota.acoes].map((p) => (
                      <li key={p.texto}>
                        {p.texto} <em>({p.fontes.map((f) => (f.registro_id.startsWith('AUDIO-') ? 'áudio' : f.registro_id)).join(', ')})</em>
                      </li>
                    ))}
                  </ul>
                  {r.nota.sintese_receptor && <p>Síntese de quem recebeu: {r.nota.sintese_receptor}</p>}
                </div>
              )}
              <div className="m-autor">{r.autor}</div>
            </article>
          )
        })}
      </div>
    </section>
  )
}
