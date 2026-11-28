import { useState } from 'react'
import type { Fonte, NotaIPASS, Ponto, Registro } from './tipos'
import './NotaPassagem.css'

interface Props {
  registro: Registro
  onAssinar?: (registroId: string) => void
  onSelecionarFonte?: (fontes: Fonte[]) => void
  mencionado?: boolean
}

const GRAVIDADE: Record<NotaIPASS['gravidade_geral'], string> = {
  instavel: 'Instável',
  atencao: 'Atenção',
  estavel: 'Estável',
}

function ListaPontos({
  titulo,
  pontos,
  onSelecionarFonte,
}: {
  titulo: string
  pontos: Ponto[]
  onSelecionarFonte?: (fontes: Fonte[]) => void
}) {
  const [aberto, setAberto] = useState<number | null>(null)
  if (!pontos.length) return null
  return (
    <div className="nota-bloco">
      <p className="fraco">
        <b>{titulo}</b>
      </p>
      <ul>
        {pontos.map((ponto, i) => {
          const audio = ponto.fontes.filter((f) => f.registro_id.startsWith('AUDIO-'))
          return (
            <li key={i}>
              <button
                className="ponto"
                onClick={() => {
                  setAberto(aberto === i ? null : i)
                  onSelecionarFonte?.(ponto.fontes)
                }}
              >
                <span>{ponto.texto}</span>
                <span className="fontes">
                  {ponto.fontes.map((f) => (
                    <span key={f.registro_id + f.trecho} className="tool">
                      {f.registro_id.startsWith('AUDIO-') ? 'áudio' : f.registro_id}
                    </span>
                  ))}
                </span>
              </button>
              {aberto === i && audio.length > 0 && (
                <blockquote className="trecho-audio">
                  {audio.map((f) => (
                    <p key={f.trecho}>
                      Na passagem falada: “<mark>{f.trecho}</mark>”
                    </p>
                  ))}
                </blockquote>
              )}
            </li>
          )
        })}
      </ul>
    </div>
  )
}

export default function NotaPassagem({ registro, onAssinar, onSelecionarFonte, mencionado }: Props) {
  const nota = registro.nota
  if (!nota) return null
  return (
    <div className={`nota-passagem g-${nota.gravidade_geral}`}>
      <div className="linha">
        <div className="chips">
          <span className={`chip gravidade g-${nota.gravidade_geral}`}>
            {GRAVIDADE[nota.gravidade_geral]}
          </span>
          {mencionado === false && <span className="chip">Não mencionado no áudio</span>}
          {registro.status === 'rascunho' ? (
            <span className="chip alerta">Aguardando ciente</span>
          ) : (
            <span className="chip ok">{registro.autor}</span>
          )}
        </div>
        <span className="tool">{registro.id}</span>
      </div>
      <p>{nota.resumo}</p>
      <ListaPontos titulo="O que mudou" pontos={nota.pontos} onSelecionarFonte={onSelecionarFonte} />
      <ListaPontos titulo="Ações" pontos={nota.acoes} onSelecionarFonte={onSelecionarFonte} />
      {nota.contingencias && (
        <div className="nota-bloco">
          <p className="fraco">
            <b>Se acontecer</b>
          </p>
          <p>{nota.contingencias}</p>
        </div>
      )}
      {nota.sintese_receptor && (
        <div className="nota-bloco sintese">
          <p className="fraco">
            <b>Síntese de quem recebeu</b>
          </p>
          <p>{nota.sintese_receptor}</p>
        </div>
      )}
      {onAssinar && registro.status === 'rascunho' && (
        <button className="btn" onClick={() => onAssinar(registro.id)}>
          Assinar
        </button>
      )}
    </div>
  )
}
