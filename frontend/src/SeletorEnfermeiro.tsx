import { primeiroNome } from './texto'
import type { Enfermeiro } from './tipos'

interface Props {
  enfermeiros: Enfermeiro[]
  atual: string
  onTrocar: (enfermeiroId: string) => void
  compacto?: boolean
}

export default function SeletorEnfermeiro({ enfermeiros, atual, onTrocar, compacto }: Props) {
  return (
    <div className={compacto ? 'seletor compacto' : 'seletor'} role="group" aria-label="Entrar como">
      {enfermeiros.map((e) => (
        <button
          key={e.id}
          className={e.id === atual ? 'on' : ''}
          aria-pressed={e.id === atual}
          onClick={() => onTrocar(e.id)}
        >
          {primeiroNome(e.nome)} ({e.turno === 'noite' ? 'noite' : 'dia'})
        </button>
      ))}
    </div>
  )
}
