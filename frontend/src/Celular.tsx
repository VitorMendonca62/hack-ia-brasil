import { useEffect, useRef, useState, type FormEvent } from 'react'
import {
  assinarRegistro,
  buscarProntuario,
  darCiente,
  falar,
  falarTexto,
  passagensPara,
} from './api'
import type { Enfermeiro, Fonte, Paciente, Passagem, Ponto, Registro, RespostaVoz } from './tipos'

type Mensagem =
  | { id: number; de: 'eu'; texto: string; audio?: boolean }
  | { id: number; de: 'bot'; texto: string }
  | { id: number; de: 'bot'; resposta: RespostaVoz; audio: boolean }
  | { id: number; de: 'bot'; passagem: Passagem }
  | { id: number; de: 'erro'; texto: string }

interface Props {
  enfermeiro: Enfermeiro
  enfermeiros: Enfermeiro[]
  pacientes: Paciente[]
  onAtualizar: () => void
  onFontes: (pacienteId: string, fontes: Fonte[]) => void
}

let proximo = 1
const hora = () => new Date().toTimeString().slice(0, 5)
const GRAVIDADE: Record<string, string> = { estavel: 'estável', atencao: 'atenção', instavel: 'instável' }

function nomeDe(enfermeiros: Enfermeiro[], id: string) {
  return enfermeiros.find((e) => e.id === id)?.nome ?? id
}

export default function Celular({ enfermeiro, enfermeiros, pacientes, onAtualizar, onFontes }: Props) {
  const [mensagens, setMensagens] = useState<Mensagem[]>([
    {
      id: proximo++,
      de: 'bot',
      texto: `Olá, ${enfermeiro.nome}. Mande um áudio ou escreva: registro uma evolução, resumo um paciente ou preparo a sua passagem de plantão.`,
    },
  ])
  const [texto, setTexto] = useState('')
  const [pacienteId, setPacienteId] = useState('')
  const [passagem, setPassagem] = useState(false)
  const [ocupado, setOcupado] = useState(false)
  const [gravando, setGravando] = useState(false)
  const gravador = useRef<MediaRecorder | null>(null)
  const vistas = useRef(new Set<string>())
  const conversa = useRef<HTMLDivElement>(null)

  useEffect(() => {
    conversa.current?.scrollTo({ top: conversa.current.scrollHeight, behavior: 'smooth' })
  }, [mensagens, ocupado])

  useEffect(() => {
    let ativo = true
    async function olhar() {
      try {
        const lista = await passagensPara(enfermeiro.id)
        const novas = lista.filter((p) => !vistas.current.has(p.id)).reverse()
        if (!ativo || novas.length === 0) return
        novas.forEach((p) => vistas.current.add(p.id))
        setMensagens((m) => [...m, ...novas.map((p) => ({ id: proximo++, de: 'bot' as const, passagem: p }))])
      } catch {
        // backend fora do ar: tenta de novo no próximo ciclo
      }
    }
    olhar()
    const timer = setInterval(olhar, 3000)
    return () => {
      ativo = false
      clearInterval(timer)
    }
  }, [enfermeiro.id])

  function adicionar(m: Mensagem) {
    setMensagens((lista) => [...lista, m])
  }

  async function enviar(chamada: () => Promise<RespostaVoz>, audio = false) {
    setOcupado(true)
    try {
      const resposta = await chamada()
      adicionar({ id: proximo++, de: 'bot', resposta, audio })
      onAtualizar()
    } catch (erro) {
      adicionar({ id: proximo++, de: 'erro', texto: (erro as Error).message })
    } finally {
      setOcupado(false)
      setPassagem(false)
    }
  }

  function pedido() {
    return {
      enfermeiro_id: enfermeiro.id,
      paciente_id: pacienteId || null,
      modo: passagem ? ('passagem' as const) : null,
    }
  }

  function enviarTexto(e: FormEvent) {
    e.preventDefault()
    const fala = texto.trim()
    if (!fala || ocupado) return
    setTexto('')
    adicionar({ id: proximo++, de: 'eu', texto: fala })
    const dados = pedido()
    enviar(() => falarTexto(fala, dados))
  }

  async function alternarGravacao() {
    if (gravando) {
      gravador.current?.stop()
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const pedacos: Blob[] = []
      const rec = new MediaRecorder(stream, { mimeType: 'audio/webm' })
      rec.ondataavailable = (e) => pedacos.push(e.data)
      rec.onstop = () => {
        stream.getTracks().forEach((t) => t.stop())
        setGravando(false)
        const audio = new Blob(pedacos, { type: 'audio/webm' })
        adicionar({ id: proximo++, de: 'eu', texto: 'Áudio enviado', audio: true })
        const dados = pedido()
        enviar(() => falar(audio, dados), true)
      }
      rec.start()
      gravador.current = rec
      setGravando(true)
      setTimeout(() => rec.state === 'recording' && rec.stop(), 120000)
    } catch {
      adicionar({ id: proximo++, de: 'erro', texto: 'Sem acesso ao microfone. Escreva a mensagem no campo abaixo.' })
    }
  }

  return (
    <div className="m-celular">
      <header className="m-celular-topo">
        <div className="m-avatar">{enfermeiro.nome.replace('Enf. ', '')[0]}</div>
        <div className="m-celular-titulo">
          <strong>Assistente do plantão</strong>
          <span>
            {enfermeiro.nome} · plantão {enfermeiro.turno}
          </span>
        </div>
        <select value={pacienteId} onChange={(e) => setPacienteId(e.target.value)} title="Paciente em foco">
          <option value="">Leito: falado</option>
          {pacientes
            .filter((p) => enfermeiro.leitos.includes(p.id))
            .map((p) => (
              <option key={p.id} value={p.id}>
                Leito {p.leito}
              </option>
            ))}
        </select>
      </header>

      <div className="m-conversa" ref={conversa}>
        {mensagens.map((m) => (
          <Balao
            key={m.id}
            m={m}
            enfermeiro={enfermeiro}
            enfermeiros={enfermeiros}
            onAtualizar={onAtualizar}
            onFontes={onFontes}
          />
        ))}
        {ocupado && <div className="m-balao m-bot m-digitando">digitando…</div>}
      </div>

      <form className="m-entrada" onSubmit={enviarTexto}>
        <button
          type="button"
          className={passagem ? 'm-chip m-ativo' : 'm-chip'}
          onClick={() => setPassagem((v) => !v)}
          title="A próxima mensagem é a passagem de plantão"
        >
          Passar plantão
        </button>
        <input
          value={texto}
          onChange={(e) => setTexto(e.target.value)}
          placeholder={passagem ? 'Fale dos pacientes para quem assume…' : 'Mensagem'}
          disabled={ocupado}
        />
        {texto.trim() ? (
          <button type="submit" className="m-redondo" disabled={ocupado} aria-label="Enviar">
            ➤
          </button>
        ) : (
          <button
            type="button"
            className={gravando ? 'm-redondo m-gravando' : 'm-redondo'}
            onClick={alternarGravacao}
            disabled={ocupado}
            aria-label={gravando ? 'Parar e enviar' : 'Gravar áudio'}
          >
            {gravando ? '■' : '🎤'}
          </button>
        )}
      </form>
    </div>
  )
}

interface BalaoProps {
  m: Mensagem
  enfermeiro: Enfermeiro
  enfermeiros: Enfermeiro[]
  onAtualizar: () => void
  onFontes: (pacienteId: string, fontes: Fonte[]) => void
}

function Balao({ m, enfermeiro, enfermeiros, onAtualizar, onFontes }: BalaoProps) {
  if (m.de === 'eu') {
    return (
      <div className="m-balao m-eu">
        {m.audio ? '🎤 ' : ''}
        {m.texto}
        <small>{hora()}</small>
      </div>
    )
  }
  if (m.de === 'erro') return <div className="m-balao m-erro">{m.texto}</div>
  if ('resposta' in m) return <RespostaBot resposta={m.resposta} audio={m.audio} enfermeiro={enfermeiro} enfermeiros={enfermeiros} onAtualizar={onAtualizar} onFontes={onFontes} />
  if ('passagem' in m) return <PassagemRecebida passagem={m.passagem} enfermeiros={enfermeiros} onAtualizar={onAtualizar} onFontes={onFontes} />
  return <div className="m-balao m-bot">{m.texto}</div>
}

function Fontes({ pacienteId, fontes, onFontes }: { pacienteId: string; fontes: Fonte[]; onFontes: Props['onFontes'] }) {
  return (
    <span className="m-fontes">
      {fontes.map((f) => (
        <button key={f.registro_id + f.trecho} className="m-fonte" title={`“${f.trecho}”`} onClick={() => onFontes(pacienteId, fontes)}>
          {f.registro_id.startsWith('AUDIO-') ? 'áudio' : f.registro_id}
        </button>
      ))}
    </span>
  )
}

function Pontos({ pacienteId, pontos, onFontes }: { pacienteId: string; pontos: Ponto[]; onFontes: Props['onFontes'] }) {
  return (
    <ul className="m-pontos">
      {pontos.map((p) => (
        <li key={p.texto}>
          {p.texto} <Fontes pacienteId={pacienteId} fontes={p.fontes} onFontes={onFontes} />
        </li>
      ))}
    </ul>
  )
}

function lerJson<T>(texto: string): T | null {
  try {
    return JSON.parse(texto) as T
  } catch {
    return null
  }
}

const NOMES_TOOLS: Record<string, string> = {
  listar_pacientes: 'Consultou a escala',
  listar_enfermeiros: 'Consultou a equipe',
  ler_prontuario: 'Leu o prontuário',
  resumir_paciente: 'Resumiu o paciente',
  registrar_evolucao: 'Registrou anotação',
  rascunhar_evolucao: 'Rascunhou a evolução',
  preparar_passagem: 'Passagem de plantão detectada',
  entregar_passagem: 'Entregou a passagem',
}

function RespostaBot({ resposta, audio, enfermeiro, enfermeiros, onAtualizar, onFontes }: Omit<BalaoProps, 'm'> & { resposta: RespostaVoz; audio: boolean }) {
  const [assinados, setAssinados] = useState<Record<string, boolean>>({})

  async function assinar(pacienteId: string, registro: Registro) {
    try {
      await assinarRegistro(pacienteId, registro.id, enfermeiro.id)
      setAssinados((a) => ({ ...a, [registro.id]: true }))
      onAtualizar()
    } catch (erro) {
      alert((erro as Error).message)
    }
  }

  return (
    <div className="m-balao m-bot">
      {audio && <div className="m-transcricao">“{resposta.transcricao}”</div>}
      <p>{resposta.resposta}</p>
      {resposta.acoes.map((acao, i) => {
        const pacienteId = String(acao.argumentos.paciente_id ?? '')
        const rotulo = NOMES_TOOLS[acao.tool] ?? acao.tool
        if (acao.tool === 'resumir_paciente') {
          const dados = lerJson<{ pontos: Ponto[] }>(acao.resultado)
          return (
            <div key={i} className="m-cartao">
              <span className="m-acao">✓ {rotulo}</span>
              {dados ? <Pontos pacienteId={pacienteId} pontos={dados.pontos} onFontes={onFontes} /> : <p>{acao.resultado}</p>}
            </div>
          )
        }
        if (acao.tool === 'registrar_evolucao' || acao.tool === 'rascunhar_evolucao') {
          const registro = lerJson<Registro>(acao.resultado)
          if (!registro?.id) return <span key={i} className="m-acao">✗ {acao.resultado}</span>
          const assinado = assinados[registro.id]
          return (
            <div key={i} className="m-cartao">
              <span className="m-acao">
                ✓ {rotulo} {registro.id} · {assinado ? 'assinado' : 'rascunho'}
              </span>
              <pre>{registro.texto}</pre>
              {!assinado && (
                <button className="m-botao" onClick={() => assinar(pacienteId, registro)}>
                  Conferi, assinar {registro.id}
                </button>
              )}
            </div>
          )
        }
        if (acao.tool === 'preparar_passagem' || acao.tool === 'entregar_passagem') {
          const ps = lerJson<Passagem>(acao.resultado)
          if (!ps?.id) return <span key={i} className="m-acao">✗ {acao.resultado}</span>
          return (
            <span key={i} className="m-acao">
              ✓ {rotulo}: {nomeDe(enfermeiros, ps.de)} → {nomeDe(enfermeiros, ps.para)} ({ps.id}, {ps.status})
            </span>
          )
        }
        return (
          <span key={i} className="m-acao">
            ✓ {rotulo}
          </span>
        )
      })}
      {resposta.passagem && (
        <div className="m-cartao">
          {resposta.passagem.pacientes.map((p) => (
            <div key={p.paciente_id}>
              Leito {p.paciente_id.replace('leito', '')}: {p.registro_id}
              {!p.mencionado_no_audio && <span className="m-selo">não mencionado no áudio</span>}
            </div>
          ))}
        </div>
      )}
      <small>{hora()}</small>
    </div>
  )
}

function comNota(fontes: Fonte[], registroId: string): Fonte[] {
  return fontes.some((f) => f.registro_id.startsWith('AUDIO-')) ? [...fontes, { registro_id: registroId, trecho: '' }] : fontes
}

function PassagemRecebida({ passagem, enfermeiros, onAtualizar, onFontes }: { passagem: Passagem; enfermeiros: Enfermeiro[]; onAtualizar: () => void; onFontes: Props['onFontes'] }) {
  const [notas, setNotas] = useState<Record<string, Registro | undefined>>({})
  const [sintese, setSintese] = useState('')
  const [status, setStatus] = useState(passagem.status)

  useEffect(() => {
    Promise.all(passagem.pacientes.map((p) => buscarProntuario(p.paciente_id))).then((prontuarios) => {
      const mapa: Record<string, Registro | undefined> = {}
      passagem.pacientes.forEach((p, i) => {
        mapa[p.paciente_id] = prontuarios[i].registros.find((r) => r.id === p.registro_id)
      })
      setNotas(mapa)
    })
  }, [passagem])

  async function ciente() {
    try {
      const nova = await darCiente(passagem.id, sintese)
      setStatus(nova.status)
      onAtualizar()
    } catch (erro) {
      alert((erro as Error).message)
    }
  }

  return (
    <div className="m-balao m-bot m-passagem">
      <p>
        <strong>{nomeDe(enfermeiros, passagem.de)}</strong> te passou o plantão ({passagem.pacientes.length} leitos).
      </p>
      {passagem.pacientes.map((p) => {
        const nota = notas[p.paciente_id]?.nota
        return (
          <div key={p.paciente_id} className="m-cartao">
            <span className="m-acao">
              Leito {p.paciente_id.replace('leito', '')} · {nota ? GRAVIDADE[nota.gravidade_geral] : '…'}
              {!p.mencionado_no_audio && <span className="m-selo">não mencionado no áudio</span>}
            </span>
            {nota && (
              <>
                <p>{nota.resumo}</p>
                <Pontos pacienteId={p.paciente_id} pontos={nota.pontos} onFontes={(id, f) => onFontes(id, comNota(f, p.registro_id))} />
                {nota.acoes.length > 0 && (
                  <>
                    <strong>Ações</strong>
                    <Pontos pacienteId={p.paciente_id} pontos={nota.acoes} onFontes={(id, f) => onFontes(id, comNota(f, p.registro_id))} />
                  </>
                )}
                {nota.contingencias && <p className="m-contingencia">{nota.contingencias}</p>}
              </>
            )}
          </div>
        )
      })}
      {status === 'ciente' ? (
        <span className="m-acao">✓ Ciente registrado no prontuário</span>
      ) : (
        <div className="m-ciente">
          <input value={sintese} onChange={(e) => setSintese(e.target.value)} placeholder="Sua síntese (o S do I-PASS)" />
          <button className="m-botao" onClick={ciente}>
            Ciente
          </button>
        </div>
      )}
      <small>{hora()}</small>
    </div>
  )
}
