// dono: C
import { useState } from 'react'
import './NotaPassagem.css'

const GRAVIDADE = {
  estavel: 'Estável',
  atencao: 'Atenção',
  instavel: 'Instável',
}

export default function NotaPassagem({ registro, onAssinar, onSelecionarAlerta }) {
  const [sintese, setSintese] = useState('')
  const [assinando, setAssinando] = useState(false)
  const nota = registro.nota
  if (!nota) return null

  const assinada = registro.status === 'assinado'

  async function assinar() {
    setAssinando(true)
    try {
      await onAssinar?.(registro.id)
    } finally {
      setAssinando(false)
    }
  }

  return (
    <article className={`nota-passagem ${assinada ? 'nota-passagem--assinada' : ''}`}>
      <header className="nota-passagem__cabecalho">
        <div>
          <h2 className="nota-passagem__titulo">Nota de passagem de plantão · I-PASS</h2>
          <span className={`nota-passagem__selo ${assinada ? 'nota-passagem__selo--assinada' : ''}`}>
            {assinada
              ? `✓ ${registro.autor}, ${registro.hora}`
              : 'Rascunho da equipe de IA, aguardando assinatura'}
          </span>
        </div>
        {!assinada && (
          <button type="button" className="nota-passagem__assinar" onClick={assinar} disabled={assinando}>
            {assinando ? 'Assinando…' : 'Assinar'}
          </button>
        )}
      </header>

      <section className="nota-passagem__secao">
        <h3><span className="nota-passagem__letra">I</span> Gravidade</h3>
        <span className={`nota-passagem__gravidade nota-passagem__gravidade--${nota.gravidade_geral}`}>
          {GRAVIDADE[nota.gravidade_geral] || nota.gravidade_geral}
        </span>
      </section>

      <section className="nota-passagem__secao">
        <h3><span className="nota-passagem__letra">P</span> Resumo do paciente</h3>
        <p>{nota.resumo}</p>
      </section>

      <section className="nota-passagem__secao">
        <h3><span className="nota-passagem__letra">A</span> Ações</h3>
        {nota.acoes.length ? (
          <ol className="nota-passagem__acoes">
            {nota.acoes.map((acao) => (
              <li key={acao.alerta_id + acao.texto}>
                <button type="button" onClick={() => onSelecionarAlerta?.(acao.alerta_id)}>
                  {acao.texto} <span className="nota-passagem__ref">{acao.alerta_id}</span>
                </button>
              </li>
            ))}
          </ol>
        ) : (
          <p>Nenhuma ação pendente.</p>
        )}
      </section>

      <section className="nota-passagem__secao">
        <h3><span className="nota-passagem__letra">S</span> Contingências</h3>
        <p>{nota.contingencias}</p>
      </section>

      <section className="nota-passagem__secao">
        <h3><span className="nota-passagem__letra">S</span> Síntese de quem recebe</h3>
        <textarea
          className="nota-passagem__sintese"
          value={sintese}
          onChange={(e) => setSintese(e.target.value)}
          placeholder="Quem assume o plantão resume aqui o que entendeu."
          rows={2}
        />
      </section>
    </article>
  )
}
