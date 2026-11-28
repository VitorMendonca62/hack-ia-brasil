import { NOME_TIPO } from './texto'
import type { TipoRegistro } from './tipos'

interface Props {
  filtros: TipoRegistro[]
  onFiltrar: (filtros: TipoRegistro[]) => void
}

const TIPOS = Object.keys(NOME_TIPO) as TipoRegistro[]

export default function FiltroTipos({ filtros, onFiltrar }: Props) {
  function alternar(tipo: TipoRegistro) {
    onFiltrar(filtros.includes(tipo) ? filtros.filter((t) => t !== tipo) : [...filtros, tipo])
  }

  return (
    <div className="abas" role="group" aria-label="Filtrar por tipo">
      <button className={filtros.length ? '' : 'on'} onClick={() => onFiltrar([])}>
        Tudo
      </button>
      {TIPOS.map((tipo) => (
        <button
          key={tipo}
          className={filtros.includes(tipo) ? 'on' : ''}
          aria-pressed={filtros.includes(tipo)}
          onClick={() => alternar(tipo)}
        >
          {NOME_TIPO[tipo]}
        </button>
      ))}
    </div>
  )
}
