import { marcar, NOME_TIPO } from './texto'
import type { Registro as TRegistro } from './tipos'

interface Props {
  registro: TRegistro
  trechos: string[]
}

export default function Registro({ registro, trechos }: Props) {
  return (
    <div className="registro-corpo">
      <p className="fraco">
        <b className={`tipo tipo-${registro.tipo}`}>{NOME_TIPO[registro.tipo]}</b> ·{' '}
        {registro.autor} · <span className="tool">{registro.id}</span>
      </p>
      <p>
        {marcar(registro.texto, trechos).map((parte, i) =>
          parte.marcado ? <mark key={i}>{parte.texto}</mark> : <span key={i}>{parte.texto}</span>,
        )}
      </p>
    </div>
  )
}
