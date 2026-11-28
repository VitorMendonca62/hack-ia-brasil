import { useEffect, useRef, useState, type FormEvent } from 'react'
import { falar, falarTexto } from './api'
import type { ModoVoz, RespostaVoz } from './tipos'
import './BotaoFalar.css'

interface Props {
  enfermeiroId: string
  pacienteId: string | null
  modo: ModoVoz
  onResposta: (resposta: RespostaVoz) => void
  placeholder?: string
  sugestoes?: string[]
}

type Estado = 'pronto' | 'ouvindo' | 'enviando' | 'erro'
type Pedido = { audio: Blob } | { texto: string }

const LIMITE_S = 120
const SEGURAR_MS = 450

const MIC = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
    <rect x="9" y="3" width="6" height="11" rx="3" />
    <path d="M5 11a7 7 0 0 0 14 0M12 18v3" />
  </svg>
)
const LIXO = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" aria-hidden="true">
    <path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" />
  </svg>
)
const ENVIAR = (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <path d="M3 20l18-8L3 4v6l12 2-12 2z" />
  </svg>
)

const relogio = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`

export default function BotaoFalar({
  enfermeiroId,
  pacienteId,
  modo,
  onResposta,
  placeholder = 'Fale ou escreva para o agente',
  sugestoes = [],
}: Props) {
  const [estado, setEstado] = useState<Estado>('pronto')
  const [erro, setErro] = useState('')
  const [segundos, setSegundos] = useState(0)
  const [texto, setTexto] = useState('')
  const gravador = useRef<MediaRecorder | null>(null)
  const pedaços = useRef<Blob[]>([])
  const descartar = useRef(false)
  const apertouEm = useRef(0)
  const [ultimo, setUltimo] = useState<Pedido | null>(null)

  useEffect(() => {
    if (estado !== 'ouvindo') return
    const id = setInterval(() => setSegundos((s) => s + 1), 1000)
    return () => clearInterval(id)
  }, [estado])

  useEffect(() => {
    if (estado === 'ouvindo' && segundos >= LIMITE_S) parar(false)
  })

  useEffect(() => () => gravador.current?.stream.getTracks().forEach((t) => t.stop()), [])

  async function enviar(pedido: Pedido) {
    setUltimo(pedido)
    setEstado('enviando')
    setErro('')
    const contexto = { enfermeiro_id: enfermeiroId, paciente_id: pacienteId, modo }
    try {
      const resposta =
        'audio' in pedido ? await falar(pedido.audio, contexto) : await falarTexto(pedido.texto, contexto)
      setEstado('pronto')
      onResposta(resposta)
    } catch (e) {
      setErro((e as Error).message)
      setEstado('erro')
    }
  }

  async function gravar() {
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setErro('Este navegador não grava áudio. Escreva no campo de texto.')
      setEstado('erro')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const tipo = MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : ''
      const rec = new MediaRecorder(stream, tipo ? { mimeType: tipo } : undefined)
      pedaços.current = []
      descartar.current = false
      rec.ondataavailable = (e) => pedaços.current.push(e.data)
      rec.onstop = () => {
        stream.getTracks().forEach((t) => t.stop())
        if (descartar.current) return
        enviar({ audio: new Blob(pedaços.current, { type: rec.mimeType || 'audio/webm' }) })
      }
      rec.start()
      gravador.current = rec
      setSegundos(0)
      setErro('')
      setEstado('ouvindo')
    } catch {
      setErro('Sem permissão para o microfone. Libere no navegador ou escreva no campo de texto.')
      setEstado('erro')
    }
  }

  function parar(jogarFora: boolean) {
    descartar.current = jogarFora
    if (gravador.current?.state === 'recording') gravador.current.stop()
    if (jogarFora) setEstado('pronto')
  }

  function apertar() {
    apertouEm.current = Date.now()
    if (estado !== 'ouvindo') gravar()
  }

  function soltar() {
    if (estado === 'ouvindo' && Date.now() - apertouEm.current > SEGURAR_MS) parar(false)
  }

  function submeter(e: FormEvent) {
    e.preventDefault()
    const t = texto.trim()
    if (!t) return
    setTexto('')
    enviar({ texto: t })
  }

  const ocupado = estado === 'enviando'

  return (
    <div className="falar">
      {sugestoes.length > 0 && (
        <div className="chips">
          {sugestoes.map((s) => (
            <button key={s} className="chip sugestao" disabled={ocupado} onClick={() => enviar({ texto: s })}>
              {s}
            </button>
          ))}
        </div>
      )}
      {estado === 'ouvindo' ? (
        <div className="gravando" role="group" aria-label="Gravando áudio">
          <button className="rb" onClick={() => parar(true)} aria-label="Descartar áudio">
            {LIXO}
          </button>
          <span className="ponto-vivo" />
          <span className="tempo">{relogio(segundos)}</span>
          <span className="onda" aria-hidden="true">
            {Array.from({ length: 24 }, (_, i) => (
              <i key={i} style={{ animationDelay: `${(i % 7) * 0.11}s` }} />
            ))}
          </span>
          <span className="fraco">Ouvindo</span>
          <button className="rb enviar" onClick={() => parar(false)} aria-label="Enviar áudio">
            {ENVIAR}
          </button>
        </div>
      ) : (
        <form className="compositor" onSubmit={submeter}>
          <label htmlFor={`fala-${modo ?? 'livre'}`} className="oculto">
            Mensagem para o agente
          </label>
          <input
            id={`fala-${modo ?? 'livre'}`}
            value={texto}
            onChange={(e) => setTexto(e.target.value)}
            placeholder={ocupado ? 'Agente transcrevendo e pensando…' : placeholder}
            disabled={ocupado}
            autoComplete="off"
          />
          {texto.trim() ? (
            <button className="micb" disabled={ocupado} aria-label="Enviar texto">
              {ENVIAR}
            </button>
          ) : (
            <button
              type="button"
              className="micb"
              disabled={ocupado}
              onPointerDown={apertar}
              onPointerUp={soltar}
              aria-label="Gravar áudio (toque ou segure)"
            >
              {MIC}
            </button>
          )}
        </form>
      )}
      {ocupado && <p className="digitando">Agente transcrevendo e pensando…</p>}
      {estado === 'erro' && (
        <div className="erro linha">
          <span>{erro}</span>
          {ultimo && (
            <button className="btn ghost" onClick={() => enviar(ultimo)}>
              Tentar de novo
            </button>
          )}
        </div>
      )}
      <p className="nota-rodape">
        Toque no microfone para gravar, ou segure e solte. Nada vai para o prontuário sem você assinar.
      </p>
    </div>
  )
}
