// dono: B
import { INFO_AGENTES, resolvido } from './revisao'
import './Alerta.css'

const GRAVIDADE = {
  alta: { icone: '▲', texto: 'Alta' },
  media: { icone: '●', texto: 'Média' },
  baixa: { icone: '▼', texto: 'Baixa' },
}

export default function Alerta({ alerta, ativo, onClick }) {
  const g = GRAVIDADE[alerta.gravidade]
  const foiResolvido = resolvido(alerta)
  const classes = ['alerta', `alerta--${alerta.gravidade}`]
  if (ativo) classes.push('alerta--ativo')
  if (foiResolvido) classes.push('alerta--resolvido')

  return (
    <button type="button" className={classes.join(' ')} onClick={onClick} aria-pressed={ativo}>
      <span className="alerta__gravidade">
        <span aria-hidden="true">{g.icone}</span> {g.texto}
      </span>
      <span className="alerta__titulo">{alerta.titulo}</span>
      <span className="alerta__rodape">
        <span className="alerta__agentes">
          {alerta.agentes.map((a) => (
            <span key={a} className={`alerta__selo alerta__selo--${a}`}>
              {INFO_AGENTES[a]?.icone} {INFO_AGENTES[a]?.nome || a}
            </span>
          ))}
        </span>
        {foiResolvido ? (
          <span className="alerta__resolvido">Resolvido em {alerta.resolvido_em}</span>
        ) : (
          <span className="alerta__ver">Ver no prontuário →</span>
        )}
      </span>
    </button>
  )
}
