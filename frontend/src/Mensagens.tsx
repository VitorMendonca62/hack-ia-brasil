import { useEffect, useState } from 'react'
import { listarEnfermeiros, listarPacientes } from './api'
import Celular from './Celular'
import Central from './Central'
import './Mensagens.css'
import type { Enfermeiro, Fonte, Paciente } from './tipos'

export default function Mensagens() {
  const [enfermeiros, setEnfermeiros] = useState<Enfermeiro[]>([])
  const [pacientes, setPacientes] = useState<Paciente[]>([])
  const [pacienteId, setPacienteId] = useState('leito3')
  const [fontes, setFontes] = useState<Fonte[]>([])
  const [versao, setVersao] = useState(0)
  const [erro, setErro] = useState('')

  useEffect(() => {
    Promise.all([listarEnfermeiros(), listarPacientes()])
      .then(([e, p]) => {
        setEnfermeiros(e)
        setPacientes(p)
      })
      .catch(() => setErro('Não consegui falar com o backend. Ele está rodando na porta 8000?'))
  }, [])

  function mostrarFontes(id: string, lista: Fonte[]) {
    if (id) setPacienteId(id)
    setFontes(lista)
  }

  if (erro) return <p className="m-aviso">{erro}</p>
  if (enfermeiros.length === 0) return <p className="m-aviso">Carregando…</p>

  return (
    <div className="m-mesa">
      {enfermeiros.map((e, i) => (
        <div key={e.id} className="m-coluna" style={{ order: i === 0 ? 0 : 2 }}>
          <Celular
            enfermeiro={e}
            enfermeiros={enfermeiros}
            pacientes={pacientes}
            onAtualizar={() => setVersao((v) => v + 1)}
            onFontes={mostrarFontes}
          />
        </div>
      ))}
      <div className="m-coluna m-meio">
        <Central
          pacientes={pacientes}
          pacienteId={pacienteId}
          onTrocar={(id) => {
            setPacienteId(id)
            setFontes([])
          }}
          fontes={fontes}
          versao={versao}
        />
      </div>
    </div>
  )
}
