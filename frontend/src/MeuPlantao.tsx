import { useCallback, useEffect, useState } from 'react'
import { buscarProntuario, darCiente, passagensPara } from './api'
import NotaPassagem from './NotaPassagem'
import { nomeLeito, primeiroNome } from './texto'
import type { Enfermeiro, Fonte, Paciente, Passagem, Registro } from './tipos'
import './MeuPlantao.css'

interface Props {
  enfermeiroId: string
  onAbrirPaciente: (pacienteId: string) => void
  onSelecionarFonte: (fontes: Fonte[], pacienteId?: string) => void
  enfermeiros?: Enfermeiro[]
  pacientes?: Paciente[]
}

const PESO = { instavel: 0, atencao: 1, estavel: 2 }

export default function MeuPlantao({
  enfermeiroId,
  onAbrirPaciente,
  onSelecionarFonte,
  enfermeiros = [],
  pacientes = [],
}: Props) {
  const [passagens, setPassagens] = useState<Passagem[] | null>(null)
  const [notas, setNotas] = useState<Record<string, Registro>>({})
  const [sinteses, setSinteses] = useState<Record<string, string>>({})
  const [erro, setErro] = useState('')

  const carregar = useCallback(async () => {
    try {
      const lista = await passagensPara(enfermeiroId)
      const ids = [...new Set(lista.flatMap((p) => p.pacientes.map((x) => x.paciente_id)))]
      const prontuarios = await Promise.all(ids.map(buscarProntuario))
      const mapa: Record<string, Registro> = {}
      for (const pr of prontuarios)
        for (const r of pr.registros) if (r.tipo === 'passagem') mapa[`${pr.paciente.id}/${r.id}`] = r
      setPassagens(lista)
      setNotas(mapa)
      setErro('')
    } catch (e) {
      setErro((e as Error).message)
    }
  }, [enfermeiroId])

  useEffect(() => {
    carregar()
    const id = setInterval(carregar, 5000)
    return () => clearInterval(id)
  }, [carregar])

  async function ciente(passagem: Passagem) {
    try {
      await darCiente(passagem.id, sinteses[passagem.id] ?? '')
      await carregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  const nome = (id: string) => enfermeiros.find((e) => e.id === id)?.nome ?? id

  if (erro && !passagens) return <div className="erro">Não consegui buscar as passagens: {erro}</div>
  if (!passagens) return <p className="fraco">Buscando passagens…</p>
  if (!passagens.length)
    return (
      <div className="card">
        <p>Nenhuma passagem chegou ainda.</p>
        <p className="nota-rodape">
          Quando quem sai gravar e entregar a passagem, ela aparece aqui. Esta tela se atualiza sozinha.
        </p>
      </div>
    )

  return (
    <div className="meu-plantao">
      {erro && <div className="erro">{erro}</div>}
      {passagens.map((ps) => {
        const itens = ps.pacientes
          .map((item) => ({ item, registro: notas[`${item.paciente_id}/${item.registro_id}`] }))
          .sort((a, b) => PESO[a.registro?.nota?.gravidade_geral ?? 'estavel'] - PESO[b.registro?.nota?.gravidade_geral ?? 'estavel'])
        const atencao = itens.filter((x) => x.registro?.nota && x.registro.nota.gravidade_geral !== 'estavel')
        return (
          <article key={ps.id} className="passagem-card">
            <div className="linha">
              <div>
                <h2>
                  {nome(ps.de)} passou {ps.pacientes.length} paciente{ps.pacientes.length > 1 ? 's' : ''}
                </h2>
                <p className="fraco">
                  {ps.criada_em} · <span className="tool">{ps.id}</span>
                </p>
              </div>
              {ps.status === 'ciente' ? (
                <span className="chip ok grande">
                  Ciente às {ps.ciente_em} · {primeiroNome(nome(ps.de))} foi avisada
                </span>
              ) : (
                <span className="chip alerta grande">Aguardando o seu ciente</span>
              )}
            </div>

            {atencao.length > 0 && (
              <section className="atencao" aria-label="Atenção primeiro">
                <h3>Atenção primeiro</h3>
                <ul>
                  {atencao.map(({ item, registro }) => (
                    <li key={item.paciente_id}>
                      <b>{nomeLeito(item.paciente_id, pacientes)}</b> · {registro.nota?.pontos[0]?.texto ?? registro.nota?.resumo}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            <details className="transcricao">
              <summary>Ouvir o que {primeiroNome(nome(ps.de))} falou (transcrição)</summary>
              <p>“{ps.transcricao}”</p>
            </details>

            <div className="grade">
              {itens.map(({ item, registro }) => {
                const p = pacientes.find((x) => x.id === item.paciente_id)
                return (
                  <div key={item.paciente_id} className="card paciente-nota">
                    <div className="linha">
                      <h3>
                        {nomeLeito(item.paciente_id, pacientes)}
                        {p ? ` · ${p.nome}` : ''}
                      </h3>
                      <button className="chip abrir" onClick={() => onAbrirPaciente(item.paciente_id)}>
                        Abrir prontuário
                      </button>
                    </div>
                    {registro ? (
                      <NotaPassagem
                        registro={registro}
                        mencionado={item.mencionado_no_audio}
                        onSelecionarFonte={(fontes) => onSelecionarFonte(fontes, item.paciente_id)}
                      />
                    ) : (
                      <p className="fraco">Nota {item.registro_id} não encontrada no prontuário.</p>
                    )}
                  </div>
                )
              })}
            </div>

            {ps.status !== 'ciente' && (
              <div className="ciente">
                <label htmlFor={`sintese-${ps.id}`}>
                  <b>Sua síntese</b>
                  <span className="fraco"> · com as suas palavras, o que você entendeu e vai fazer primeiro</span>
                </label>
                <textarea
                  id={`sintese-${ps.id}`}
                  value={sinteses[ps.id] ?? ''}
                  onChange={(e) => setSinteses({ ...sinteses, [ps.id]: e.target.value })}
                  rows={3}
                />
                <button className="btn" onClick={() => ciente(ps)}>
                  Dar ciente
                </button>
              </div>
            )}
          </article>
        )
      })}
    </div>
  )
}
