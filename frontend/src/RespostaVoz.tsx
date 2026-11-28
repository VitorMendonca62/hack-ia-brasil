import { nomeLeito, primeiroNome } from './texto'
import type { AcaoVoz, Enfermeiro, Fonte, Paciente, Ponto, RespostaVoz as TResposta } from './tipos'
import './RespostaVoz.css'

interface Props {
  resposta: TResposta
  onSelecionarFonte: (fontes: Fonte[], pacienteId?: string) => void
  enfermeiros?: Enfermeiro[]
  pacientes?: Paciente[]
}

function ler<T>(resultado: string): T | null {
  try {
    return JSON.parse(resultado) as T
  } catch {
    return null
  }
}

export default function RespostaVoz({ resposta, onSelecionarFonte, enfermeiros = [], pacientes = [] }: Props) {
  const nome = (id: string) => primeiroNome(enfermeiros.find((e) => e.id === id)?.nome ?? id)
  const leito = (id: unknown) => nomeLeito(String(id ?? ''), pacientes).toLowerCase()

  function descrever(acao: AcaoVoz): string {
    const a = acao.argumentos
    switch (acao.tool) {
      case 'listar_pacientes':
        return 'Listou os seus leitos'
      case 'ler_prontuario':
        return `Leu o prontuário do ${leito(a.paciente_id)}`
      case 'registrar_evolucao': {
        const r = ler<{ id: string }>(acao.resultado)
        return r?.id ? `Registrou ${r.id} em rascunho no ${leito(a.paciente_id)}` : acao.resultado
      }
      case 'rascunhar_evolucao': {
        const r = ler<{ id: string }>(acao.resultado)
        return r?.id ? `Rascunhou a evolução das 24h (${r.id}) do ${leito(a.paciente_id)}` : acao.resultado
      }
      case 'resumir_paciente':
        return `Resumiu o ${leito(a.paciente_id)}`
      case 'listar_enfermeiros':
        return 'Consultou a escala de enfermagem'
      case 'preparar_passagem': {
        const p = ler<{ de: string; para: string }>(acao.resultado)
        return p?.de ? `Passagem de plantão detectada: ${nome(p.de)} → ${nome(p.para)}` : acao.resultado
      }
      case 'entregar_passagem': {
        const p = ler<{ id: string; para: string }>(acao.resultado)
        return p?.id ? `Entregou a passagem ${p.id} para ${nome(p.para)}` : acao.resultado
      }
      default:
        return acao.tool
    }
  }

  const resumos = resposta.acoes
    .filter((a) => a.tool === 'resumir_paciente')
    .map((a) => ({
      pacienteId: String(a.argumentos.paciente_id ?? ''),
      pontos: ler<{ pontos: Ponto[] }>(a.resultado)?.pontos ?? [],
    }))
    .filter((r) => r.pontos.length)
  const passagem = resposta.passagem

  return (
    <section className="resposta" aria-live="polite">
      <div className="msg eu">
        <span className="fraco">Você disse</span>
        <p>“{resposta.transcricao}”</p>
      </div>
      <div className="msg ia">
        {resposta.resposta && <p className="texto-resposta">{resposta.resposta}</p>}

        {resumos.map((r) => (
          <div key={r.pacienteId} className="resumo">
            <p className="fraco">
              <b>{nomeLeito(r.pacienteId, pacientes)}</b> · toque num ponto para ver a fonte
            </p>
            {r.pontos.map((ponto, i) => (
              <button key={i} className="ponto" onClick={() => onSelecionarFonte(ponto.fontes, r.pacienteId)}>
                <span>{ponto.texto}</span>
                <span className="fontes">
                  {ponto.fontes.map((f) => (
                    <span key={f.registro_id + f.trecho} className="tool">
                      {f.registro_id}
                    </span>
                  ))}
                </span>
              </button>
            ))}
          </div>
        ))}

        {resposta.registros.map((r) => (
          <div key={r.id} className="criado">
            <b>{r.id} entrou em rascunho.</b> Confira o texto no prontuário e assine.
          </div>
        ))}

        {passagem && (
          <div className="passagem-detectada">
            <p>
              <b>
                Passagem de plantão detectada: {nome(passagem.de)} → {nome(passagem.para)}
              </b>
            </p>
            <ul>
              {passagem.pacientes.map((p) => (
                <li key={p.paciente_id}>
                  {nomeLeito(p.paciente_id, pacientes)} · <span className="tool">{p.registro_id}</span>
                  {!p.mencionado_no_audio && <span className="chip">não mencionado no áudio</span>}
                </li>
              ))}
            </ul>
            <p className="fraco">
              {passagem.status === 'rascunho'
                ? `Ainda em rascunho. Diga “pode entregar” para mandar para ${nome(passagem.para)}.`
                : `Entregue para ${nome(passagem.para)}. Aguardando o ciente.`}
            </p>
          </div>
        )}

        {resposta.acoes.length > 0 && (
          <div className="acoes">
            <p className="fraco">O que o agente fez</p>
            <ul>
              {resposta.acoes.map((a, i) => (
                <li key={i}>
                  {descrever(a)} <span className="tool">{a.tool}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        <p className="nota-rodape">O agente é uma IA e pode errar. Confira antes de assinar.</p>
      </div>
    </section>
  )
}
