// dono: A
export default function Prontuario({ registros }) {
  const porDia = {}
  for (const r of registros) {
    if (!porDia[r.dia]) porDia[r.dia] = []
    porDia[r.dia].push(r)
  }

  return (
    <div>
      {Object.keys(porDia).map((dia) => (
        <section key={dia}>
          <h3>Dia {dia}</h3>
          {porDia[dia].map((r) => (
            <p key={r.id}>
              <b>{r.hora} · {r.tipo} · {r.autor}</b>
              {r.status === 'rascunho' && ' (rascunho)'}
              <br />
              {r.texto}
            </p>
          ))}
        </section>
      ))}
    </div>
  )
}
