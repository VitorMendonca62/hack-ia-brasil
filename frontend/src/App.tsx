import { useEffect, useState, type FormEvent } from 'react'
import { chat, health } from './api'

function App() {
  const [status, setStatus] = useState('verificando...')
  const [message, setMessage] = useState('')
  const [reply, setReply] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    health()
      .then((r) => setStatus(r.status))
      .catch(() => setStatus('offline'))
  }, [])

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    if (!message.trim()) return
    setLoading(true)
    try {
      const res = await chat(message)
      setReply(res.reply)
    } catch (err) {
      setReply(`Erro: ${(err as Error).message}`)
    } finally {
      setLoading(false)
    }
  }

  return (
    <main className="container">
      <h1>Hack IA Brasil</h1>
      <p>
        API: <strong>{status}</strong>
      </p>
      <form onSubmit={handleSubmit}>
        <input
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Digite uma mensagem"
        />
        <button type="submit" disabled={loading}>
          {loading ? 'Enviando...' : 'Enviar'}
        </button>
      </form>
      {reply && <p className="reply">{reply}</p>}
    </main>
  )
}

export default App
