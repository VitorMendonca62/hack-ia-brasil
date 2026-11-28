import { useCallback, useEffect, useState } from 'react'
import {
  assinarRegistro,
  buscarProntuario,
  listarEnfermeiros,
  listarPacientes,
  passagensPara,
} from './api'
import BotaoFalar from './BotaoFalar'
import Mensagens from './Mensagens'
import MeuPlantao from './MeuPlantao'
import Prontuario from './Prontuario'
import RespostaVoz from './RespostaVoz'
import SeletorEnfermeiro from './SeletorEnfermeiro'
import { primeiroNome } from './texto'
import type {
  Enfermeiro,
  Fonte,
  Paciente,
  Passagem,
  Prontuario as TProntuario,
  RespostaVoz as TResposta,
  TipoRegistro,
} from './tipos'
import './App.css'

type Tela = 'inicio' | 'paciente' | 'agente' | 'passagem' | 'recebimento' | 'escala' | 'bot'

const ICONES: Record<Exclude<Tela, 'paciente'>, string> = {
  inicio: 'M3 11l9-7 9 7v9H3z',
  recebimento: 'M20 12H6M11 6l-6 6 6 6',
  agente: 'M4 5h16v11H8l-4 4z',
  passagem: 'M4 12h14M13 6l6 6-6 6',
  escala: 'M3 5h18v16H3zM3 10h18M8 3v4M16 3v4',
  bot: 'M7 3h10v18H7zM11 18h2',
}
const NOMES: Record<Exclude<Tela, 'paciente'>, string> = {
  inicio: 'Início',
  recebimento: 'Receber',
  agente: 'Agente',
  passagem: 'Passar plantão',
  escala: 'Escala',
  bot: 'Bot (celular)',
}
const HORARIO = { noite: '19:00–07:00', dia: '07:00–19:00' }

function lerHash(): { tela: Tela; pacienteId: string | null } {
  const h = location.hash.slice(1) || 'inicio'
  if (h.startsWith('paciente-')) return { tela: 'paciente', pacienteId: h.slice(9) }
  return { tela: (h in NOMES ? h : 'inicio') as Tela, pacienteId: null }
}

function ir(tela: Tela, pacienteId?: string) {
  location.hash = tela === 'paciente' && pacienteId ? `paciente-${pacienteId}` : tela
}

function Icone({ d }: { d: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
      <path d={d} />
    </svg>
  )
}

export default function App() {
  const [enfermeiros, setEnfermeiros] = useState<Enfermeiro[]>([])
  const [enfermeiroId, setEnfermeiroId] = useState('')
  const [pacientes, setPacientes] = useState<Paciente[]>([])
  const [pacienteId, setPacienteId] = useState<string | null>(lerHash().pacienteId)
  const [prontuario, setProntuario] = useState<TProntuario | null>(null)
  const [prontuarios, setProntuarios] = useState<Record<string, TProntuario>>({})
  const [respostaVoz, setRespostaVoz] = useState<TResposta | null>(null)
  const [fontesAtivas, setFontesAtivas] = useState<Fonte[]>([])
  const [filtros, setFiltros] = useState<TipoRegistro[]>([])
  const [tela, setTela] = useState<Tela>(lerHash().tela)
  const [recebidas, setRecebidas] = useState<Passagem[]>([])
  const [erro, setErro] = useState('')
  const [aviso, setAviso] = useState('')

  const eu = enfermeiros.find((e) => e.id === enfermeiroId)
  const meus = pacientes.filter((p) => eu?.leitos.includes(p.id))

  useEffect(() => {
    Promise.all([listarEnfermeiros(), listarPacientes()])
      .then(([es, ps]) => {
        setEnfermeiros(es)
        setPacientes(ps)
        setEnfermeiroId((atual) => atual || es[0]?.id || '')
      })
      .catch((e: Error) => setErro(`A API não respondeu (${e.message}). O backend está rodando na porta 8000?`))
  }, [])

  useEffect(() => {
    const mudou = () => {
      const h = lerHash()
      setTela(h.tela)
      if (h.pacienteId) setPacienteId(h.pacienteId)
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', mudou)
    return () => window.removeEventListener('hashchange', mudou)
  }, [])

  const recarregar = useCallback(async () => {
    if (!eu) return
    const lista = await Promise.all(eu.leitos.map(buscarProntuario))
    setProntuarios(Object.fromEntries(lista.map((p) => [p.paciente.id, p])))
    if (pacienteId) setProntuario(lista.find((p) => p.paciente.id === pacienteId) ?? (await buscarProntuario(pacienteId)))
  }, [eu, pacienteId])

  useEffect(() => {
    recarregar().catch((e: Error) => setErro(e.message))
  }, [recarregar, tela])

  useEffect(() => {
    if (!enfermeiroId) return
    const buscar = () => passagensPara(enfermeiroId).then(setRecebidas).catch(() => {})
    buscar()
    const id = setInterval(buscar, 5000)
    return () => clearInterval(id)
  }, [enfermeiroId])

  useEffect(() => {
    if (!aviso) return
    const id = setTimeout(() => setAviso(''), 2400)
    return () => clearTimeout(id)
  }, [aviso])

  function trocar(id: string) {
    setEnfermeiroId(id)
    setRespostaVoz(null)
    setFontesAtivas([])
    const outro = enfermeiros.find((e) => e.id === id)
    ir(outro?.turno === 'dia' ? 'recebimento' : 'inicio')
  }

  function abrirPaciente(id: string) {
    setPacienteId(id)
    setFontesAtivas([])
    setFiltros([])
    ir('paciente', id)
  }

  function selecionarFonte(fontes: Fonte[], id?: string) {
    setFontesAtivas(fontes)
    const alvo = id ?? pacienteId
    if (alvo && (tela !== 'paciente' || alvo !== pacienteId)) {
      setPacienteId(alvo)
      ir('paciente', alvo)
    }
  }

  async function aoResponder(resposta: TResposta) {
    setRespostaVoz(resposta)
    setFontesAtivas([])
    if (resposta.registros.length) setAviso(`${resposta.registros.map((r) => r.id).join(', ')} em rascunho`)
    if (resposta.passagem)
      setAviso(resposta.passagem.status === 'rascunho' ? 'Passagem de plantão detectada' : 'Passagem entregue')
    await recarregar().catch(() => {})
  }

  async function assinar(registroId: string) {
    if (!pacienteId) return
    try {
      await assinarRegistro(pacienteId, registroId, enfermeiroId)
      setAviso(`${registroId} assinado`)
      await recarregar()
    } catch (e) {
      setErro((e as Error).message)
    }
  }

  const pendentesCiente = recebidas.filter((p) => p.status === 'entregue').length
  const menu: Exclude<Tela, 'paciente'>[] =
    eu?.turno === 'dia'
      ? ['recebimento', 'inicio', 'agente', 'passagem', 'escala', 'bot']
      : ['inicio', 'agente', 'passagem', 'recebimento', 'escala', 'bot']

  function conversa(paciente: string | null, sugestoes: string[], modo: 'passagem' | null = null) {
    return (
      <div className="card conversa">
        <BotaoFalar
          key={`${enfermeiroId}-${paciente}-${modo}`}
          enfermeiroId={enfermeiroId}
          pacienteId={paciente}
          modo={modo}
          onResposta={aoResponder}
          sugestoes={sugestoes}
          placeholder={modo ? 'Fale dos pacientes, um por vez, citando o leito' : undefined}
        />
        {respostaVoz && (
          <RespostaVoz
            resposta={respostaVoz}
            onSelecionarFonte={selecionarFonte}
            enfermeiros={enfermeiros}
            pacientes={pacientes}
          />
        )}
      </div>
    )
  }

  function vInicio() {
    if (!eu) return null
    const rascunhos = meus.flatMap((p) =>
      (prontuarios[p.id]?.registros ?? [])
        .filter((r) => r.status === 'rascunho' && r.tipo === 'enfermagem')
        .map((r) => ({ p, r })),
    )
    return (
      <>
        <div className="topo">
          <div>
            <h1>
              {eu.turno === 'noite' ? 'Boa noite' : 'Bom dia'}, {primeiroNome(eu.nome)}.
            </h1>
            <p className="sub">
              {meus.length} pacientes no seu plantão · {HORARIO[eu.turno]}
            </p>
          </div>
          <a className="btn" href={eu.turno === 'noite' ? '#passagem' : '#recebimento'}>
            {eu.turno === 'noite' ? 'Passar plantão' : 'Receber plantão'}
          </a>
        </div>
        {rascunhos.length > 0 && (
          <section className="atencao" aria-label="Para assinar">
            <h3>Para conferir e assinar</h3>
            <ul>
              {rascunhos.map(({ p, r }) => (
                <li key={r.id}>
                  <button className="link" onClick={() => abrirPaciente(p.id)}>
                    <b>Leito {p.leito}</b> · {r.id} ditado às {r.hora}
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}
        <div className="grade2">
          {meus.map((p) => {
            const regs = prontuarios[p.id]?.registros ?? []
            const n = regs.filter((r) => r.status === 'rascunho').length
            const ultima = regs.filter((r) => r.tipo === 'enfermagem').at(-1)
            return (
              <button key={p.id} className="pt" onClick={() => abrirPaciente(p.id)}>
                <div className="linha">
                  <h3>
                    Leito {p.leito} · {p.nome}
                  </h3>
                  <span className="fraco">{p.idade} anos</span>
                </div>
                <p className="fraco">
                  {p.motivo_internacao} · {p.dia_internacao}º dia
                </p>
                {ultima && (
                  <p className="ultima">
                    <b>{ultima.hora}</b> {ultima.texto}
                  </p>
                )}
                <div className="chips">
                  {n > 0 ? (
                    <span className="chip alerta">
                      {n} rascunho{n > 1 ? 's' : ''}
                    </span>
                  ) : (
                    <span className="chip">Nada para assinar</span>
                  )}
                </div>
              </button>
            )
          })}
        </div>
        <div className="card linha">
          <div>
            <h2>Pergunte ao agente</h2>
            <p className="fraco">Por voz ou texto, sobre os pacientes do seu plantão.</p>
          </div>
          <a className="btn ghost" href="#agente">
            Abrir o agente
          </a>
        </div>
      </>
    )
  }

  function vPaciente() {
    if (!prontuario || prontuario.paciente.id !== pacienteId)
      return <p className="fraco">Abrindo o prontuário…</p>
    const p = prontuario.paciente
    return (
      <>
        <a href="#inicio" className="voltar">
          ← Meus pacientes
        </a>
        <div className="topo">
          <div>
            <h1>
              {p.nome}, {p.idade}
            </h1>
            <p className="sub">
              Leito {p.leito} · {p.motivo_internacao} · {p.dia_internacao}º dia de internação
            </p>
          </div>
        </div>
        <div className="dividido">
          <div className="lado">
            <h2>Assistente</h2>
            {conversa(p.id, [`Como está o leito ${p.leito}?`])}
          </div>
          <div className="lado">
            <h2>Prontuário</h2>
            <Prontuario
              registros={prontuario.registros}
              fontesAtivas={fontesAtivas}
              filtros={filtros}
              onFiltrar={setFiltros}
              onAssinar={assinar}
              onSelecionarFonte={setFontesAtivas}
            />
          </div>
        </div>
      </>
    )
  }

  function vAgente() {
    return (
      <>
        <div className="topo">
          <div>
            <h1>Agente</h1>
            <p className="sub">Pergunte por voz ou texto sobre os seus pacientes</p>
          </div>
        </div>
        {conversa(null, ['Quais são os meus pacientes?', ...meus.map((p) => `Como está o leito ${p.leito}?`)])}
      </>
    )
  }

  function vPassagem() {
    if (!eu) return null
    const quemAssume = enfermeiros.filter((e) => e.id !== eu.id && e.turno !== eu.turno)
    const ps = respostaVoz?.passagem
    return (
      <>
        <div className="topo">
          <div>
            <h1>Passagem de plantão</h1>
            <p className="sub">Seu turno: {HORARIO[eu.turno]}</p>
          </div>
        </div>
        <section className="hero">
          <p className="hero-rotulo">Como funciona</p>
          <h2>
            Fale dos seus pacientes{quemAssume[0] ? ` para ${primeiroNome(quemAssume[0].nome)}` : ''}.
          </h2>
          <p>
            Diga para quem é a passagem e fale de um paciente por vez, citando o leito. O agente junta o que
            você falar com o prontuário de cada paciente e escreve uma nota I-PASS com as fontes. Leito que
            você não citar entra como “não mencionado no áudio”.
          </p>
          {quemAssume.length > 0 && (
            <p className="hero-rotulo">
              Na escala, assume: {quemAssume.map((e) => `${e.nome} (${HORARIO[e.turno]})`).join(', ')}
            </p>
          )}
        </section>
        {conversa(null, [], 'passagem')}
        {ps && ps.status !== 'rascunho' && (
          <div className="sucesso linha">
            <span>
              Passagem {ps.id} entregue. {primeiroNome(enfermeiros.find((e) => e.id === ps.para)?.nome ?? '')}{' '}
              já vê em “Receber”.
            </span>
            <button className="btn" onClick={() => trocar(ps.para)}>
              Ver como quem recebe
            </button>
          </div>
        )}
        <p className="nota-rodape">
          A passagem sempre pede confirmação: o agente só cria rascunhos, e a nota só vale depois do ciente de
          quem assume.
        </p>
      </>
    )
  }

  function vRecebimento() {
    if (!eu) return null
    return (
      <>
        <div className="topo">
          <div>
            <h1>Receber plantão</h1>
            <p className="sub">Passagens entregues para {eu.nome}</p>
          </div>
        </div>
        <MeuPlantao
          key={enfermeiroId}
          enfermeiroId={enfermeiroId}
          onAbrirPaciente={abrirPaciente}
          onSelecionarFonte={selecionarFonte}
          enfermeiros={enfermeiros}
          pacientes={pacientes}
        />
      </>
    )
  }

  function vEscala() {
    return (
      <>
        <div className="topo">
          <div>
            <h1>Escala</h1>
            <p className="sub">Enfermaria · quem está em cada turno</p>
          </div>
        </div>
        <div className="card">
          <table>
            <thead>
              <tr>
                <th>Enfermeiro</th>
                <th>Turno</th>
                <th>Horário</th>
                <th>Leitos</th>
              </tr>
            </thead>
            <tbody>
              {enfermeiros.map((e) => (
                <tr key={e.id}>
                  <td>
                    <b>{e.nome}</b>
                  </td>
                  <td>{e.turno === 'noite' ? 'Noturno' : 'Diurno'}</td>
                  <td className="sem-quebra">{HORARIO[e.turno]}</td>
                  <td>
                    {e.leitos.map((id) => pacientes.find((p) => p.id === id)?.leito ?? id).join(', ')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="nota-rodape">
          O agente consulta esta escala com <span className="tool">listar_enfermeiros</span> para saber quem
          assume.
        </p>
      </>
    )
  }

  const telas = {
    inicio: vInicio,
    paciente: vPaciente,
    agente: vAgente,
    passagem: vPassagem,
    recebimento: vRecebimento,
    escala: vEscala,
    bot: () => <Mensagens />,
  }

  return (
    <div className="casca">
      <nav className="lateral" aria-label="Menu">
        <div className="marca">Repasse</div>
        <div className="nav">
          {menu.map((t) => (
            <a
              key={t}
              href={`#${t}`}
              className={tela === t || (t === 'inicio' && tela === 'paciente') ? 'on' : ''}
              aria-current={tela === t ? 'page' : undefined}
            >
              <Icone d={ICONES[t]} />
              <span>{NOMES[t]}</span>
              {t === 'recebimento' && pendentesCiente > 0 && <b className="selo">{pendentesCiente}</b>}
            </a>
          ))}
        </div>
        {eu && (
          <div className="quem">
            <b>{eu.nome}</b>
            Enfermaria · {eu.turno === 'noite' ? 'Noturno' : 'Diurno'} {HORARIO[eu.turno]}
            <SeletorEnfermeiro enfermeiros={enfermeiros} atual={enfermeiroId} onTrocar={trocar} />
          </div>
        )}
      </nav>
      <main className={tela === 'bot' ? 'largo' : undefined}>
        {enfermeiros.length > 0 && (
          <div className="seletor-movel">
            <SeletorEnfermeiro enfermeiros={enfermeiros} atual={enfermeiroId} onTrocar={trocar} compacto />
          </div>
        )}
        {erro && (
          <div className="erro linha">
            <span>{erro}</span>
            <button className="btn ghost" onClick={() => setErro('')}>
              Fechar
            </button>
          </div>
        )}
        {eu && telas[tela]()}
        <p className="nota-rodape">Pacientes fictícios · Hack IA Brasil</p>
      </main>
      <div className={aviso ? 'toast mostrar' : 'toast'} role="status">
        {aviso}
      </div>
    </div>
  )
}
