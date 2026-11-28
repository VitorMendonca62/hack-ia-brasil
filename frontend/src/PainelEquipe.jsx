// dono: B
import Alerta from './Alerta'
import CardAgente from './CardAgente'
import { AGENTES, resolvido } from './revisao'
import './PainelEquipe.css'

export default function PainelEquipe({ estados = {}, alertas = [], alertaAtivoId, onSelecionarAlerta, onTentarDeNovo }) {
  const todosConcluidos = AGENTES.every((a) => ['concluido', 'erro'].includes(estados[a]?.status))
  const ativos = alertas.filter((a) => !resolvido(a))

  return (
    <aside className="painel-equipe">
      <h2 className="painel-equipe__titulo">Equipe de revisão</h2>

      <div className="painel-equipe__cards">
        {AGENTES.map((agente) => (
          <div key={agente}>
            <CardAgente agente={agente} estado={estados[agente]} />
            {estados[agente]?.status === 'erro' && (
              <button type="button" className="painel-equipe__tentar" onClick={() => onTentarDeNovo?.(agente)}>
                Tentar de novo
              </button>
            )}
          </div>
        ))}
      </div>

      {alertas.length > 0 && (
        <>
          <h3 className="painel-equipe__subtitulo">
            Alertas <span className="painel-equipe__contagem">{ativos.length}</span>
          </h3>
          <ul className="painel-equipe__alertas">
            {alertas.map((alerta) => (
              <li key={alerta.id}>
                <Alerta
                  alerta={alerta}
                  ativo={alerta.id === alertaAtivoId}
                  onClick={() => onSelecionarAlerta?.(alerta.id)}
                />
              </li>
            ))}
          </ul>
        </>
      )}

      {todosConcluidos && alertas.length === 0 && (
        <p className="painel-equipe__vazio">Nenhum risco encontrado pela equipe.</p>
      )}
    </aside>
  )
}
