// dono: A
const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function pedir(caminho, opcoes) {
  const resp = await fetch(BASE + caminho, opcoes)
  if (!resp.ok) throw new Error(`${resp.status} em ${caminho}`)
  return resp.json()
}

function postJson(caminho, corpo) {
  return pedir(caminho, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(corpo),
  })
}

export const listarPacientes = () => pedir('/pacientes')

export const buscarProntuario = (id) => pedir(`/pacientes/${id}/prontuario`)

export const criarRegistro = (id, registro) => postJson(`/pacientes/${id}/registros`, registro)

export const rodarAgente = (id, agente) => postJson(`/pacientes/${id}/agentes/${agente}`, {})

export const gerarSintese = (id, achados) => postJson(`/pacientes/${id}/sintese`, { achados })

export function transcrever(audio) {
  const form = new FormData()
  form.append('audio', audio)
  return pedir('/transcricao', { method: 'POST', body: form })
}
