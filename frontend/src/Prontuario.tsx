import { useEffect, useRef } from 'react'
import FiltroTipos from './FiltroTipos'
import NotaPassagem from './NotaPassagem'
import Registro from './Registro'
import type { Fonte, Registro as TRegistro, TipoRegistro } from './tipos'
import './Prontuario.css'

interface Props {
  registros: TRegistro[]
  fontesAtivas: Fonte[]
  filtros: TipoRegistro[]
  onFiltrar: (filtros: TipoRegistro[]) => void
  onAssinar: (registroId: string) => void
  onSelecionarFonte?: (fontes: Fonte[]) => void
}

const ordem = (r: TRegistro) => r.dia * 10000 + Number(r.hora.replace(':', ''))

export default function Prontuario({
  registros,
  fontesAtivas,
  filtros,
  onFiltrar,
  onAssinar,
  onSelecionarFonte,
}: Props) {
  const lista = useRef<HTMLDivElement>(null)
  const citados = new Set(fontesAtivas.map((f) => f.registro_id))

  useEffect(() => {
    const primeiro = fontesAtivas.find((f) => !f.registro_id.startsWith('AUDIO-'))
    if (!primeiro) return
    lista.current
      ?.querySelector(`[data-registro="${primeiro.registro_id}"]`)
      ?.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }, [fontesAtivas])

  const visiveis = registros
    .filter((r) => !filtros.length || filtros.includes(r.tipo) || citados.has(r.id))
    .sort((a, b) => ordem(b) - ordem(a))
  const dias = [...new Set(visiveis.map((r) => r.dia))]

  return (
    <section className="prontuario" aria-label="Prontuário">
      <FiltroTipos filtros={filtros} onFiltrar={onFiltrar} />
      <div className="card linha-tempo" ref={lista}>
        {!visiveis.length && <p className="fraco">Nenhum registro com esse filtro.</p>}
        {dias.map((dia) => (
          <div key={dia}>
            <h3 className="dia">Dia {dia} de internação</h3>
            {visiveis
              .filter((r) => r.dia === dia)
              .map((r) => {
                const trechos = fontesAtivas
                  .filter((f) => f.registro_id === r.id)
                  .map((f) => f.trecho)
                const classes = [
                  'evento',
                  citados.has(r.id) ? 'citado' : '',
                  r.status === 'rascunho' ? 'rascunho' : '',
                ].join(' ')
                return (
                  <article key={r.id} className={classes} data-registro={r.id}>
                    <span className="hora">{r.hora}</span>
                    <div className="evento-corpo">
                      {r.tipo === 'passagem' && r.nota ? (
                        <NotaPassagem registro={r} onSelecionarFonte={onSelecionarFonte} />
                      ) : (
                        <Registro registro={r} trechos={trechos} />
                      )}
                      {r.status === 'rascunho' && r.tipo === 'enfermagem' && (
                        <div className="linha rascunho-acoes">
                          <span className="chip alerta">Rascunho do agente · confira antes</span>
                          <button className="btn" onClick={() => onAssinar(r.id)}>
                            Assinar
                          </button>
                        </div>
                      )}
                      {r.status === 'assinado' && r.tipo === 'enfermagem' && (
                        <span className="chip ok">Assinado</span>
                      )}
                    </div>
                  </article>
                )
              })}
          </div>
        ))}
      </div>
    </section>
  )
}
