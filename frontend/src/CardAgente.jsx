// dono: B
import { INFO_AGENTES } from './revisao'
import './CardAgente.css'

function textoEstado({ status, total }) {
  if (status === 'lendo') return 'Lendo o prontuário…'
  if (status === 'erro') return 'Não foi possível revisar'
  if (status === 'concluido') {
    if (total === 0) return 'Nenhum risco encontrado'
    return total === 1 ? '1 achado' : `${total} achados`
  }
  return 'Aguardando revisão'
}

export default function CardAgente({ agente, estado }) {
  const info = INFO_AGENTES[agente]
  const status = estado?.status || 'nao_revisado'

  return (
    <div className={`card-agente card-agente--${agente} card-agente--${status}`}>
      <span className="card-agente__icone" aria-hidden="true">{info.icone}</span>
      <div>
        <div className="card-agente__nome">{info.nome}</div>
        <div className="card-agente__estado">
          {status === 'lendo' && <span className="card-agente__spinner" aria-hidden="true" />}
          {status === 'concluido' && '✓ '}
          {status === 'erro' && '⚠ '}
          {textoEstado(estado || {})}
        </div>
      </div>
    </div>
  )
}
