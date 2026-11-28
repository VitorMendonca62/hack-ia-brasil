// dono: A
import { useEffect, useState } from 'react'
import { listarPacientes, buscarProntuario } from './api'
import Prontuario from './Prontuario'
import PainelEquipe from './PainelEquipe'

export default function App() {
  const [pacientes, setPacientes] = useState([])
  const [pacienteId, setPacienteId] = useState(null)
  const [prontuario, setProntuario] = useState(null)

  useEffect(() => {
    listarPacientes().then((lista) => {
      setPacientes(lista)
      if (lista.length) setPacienteId(lista[0].id)
    })
  }, [])

  useEffect(() => {
    if (pacienteId) buscarProntuario(pacienteId).then(setProntuario)
  }, [pacienteId])

  return (
    <div>
      <select value={pacienteId || ''} onChange={(e) => setPacienteId(e.target.value)}>
        {pacientes.map((p) => (
          <option key={p.id} value={p.id}>
            Leito {p.leito} - {p.nome}
          </option>
        ))}
      </select>
      <div style={{ display: 'flex', gap: 24 }}>
        <div style={{ flex: 1 }}>
          {prontuario && <Prontuario registros={prontuario.registros} />}
        </div>
        <div style={{ flex: 1 }}>
          <PainelEquipe pacienteId={pacienteId} />
        </div>
      </div>
    </div>
  )
}
