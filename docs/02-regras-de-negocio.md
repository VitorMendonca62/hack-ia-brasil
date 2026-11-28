# 02 — Regras de Negócio

## 1. Regra da fonte (contrato central)
1.1. Todo `Achado` e todo `Alerta` têm `fontes` com **pelo menos uma** `Fonte {registro_id, trecho}`.
1.2. O `registro_id` precisa existir no prontuário do paciente.
1.3. O `trecho` precisa estar contido no `texto` do registro, comparado depois de normalizar maiúsculas e espaços (`prontuario.normalizar`).
1.4. A checagem é feita por `prontuario.trecho_existe(paciente_id, registro_id, trecho)`. Se uma fonte falhar, ela é removida. Se o item ficar sem fontes, ele é **descartado** e logado, e **não aparece**.
1.5. A checagem é feita por código, nunca só por prompt.

## 2. Agentes
2.1. São 4 agentes (`contrato.NomeAgente`), com estes focos:

| Agente | Foco |
|---|---|
| `clinico` | Evolução do quadro, exames alterados sem conduta, pendências |
| `enfermagem` | Sinais vitais, risco de queda (Morse), lesão por pressão, dispositivos, intercorrências |
| `farmacia` | Doses, interações, ajuste renal, medicamento incompatível com o estado atual (ex.: jejum) |
| `nutricao` | Jejum, aceitação da dieta, glicemia × aporte, risco nutricional |

2.2. Os agentes leem **o prontuário inteiro, de todos os dias** (`dia` e `hora`).
2.3. Cada `Achado` tem `titulo`, `gravidade`, `explicacao`, `acao_sugerida` e `fontes`.
2.4. Agente sem achados devolve `achados: []`, e isso não é erro.

## 3. Gravidade e fadiga de alertas
3.1. A gravidade é `alta`, `media` ou `baixa`.
3.2. A ordem dos alertas é por gravidade e depois pelo número de `agentes` envolvidos (decrescente).
3.3. São exibidos **no máximo 5 alertas** por paciente. Os demais ficam atrás de um "ver todos".

## 4. Síntese (sintese.py)
4.1. Achados de agentes diferentes que tratam do mesmo problema viram **um único** `Alerta`, com `agentes` e `fontes` unidos e `achado_ids` apontando para a origem.
4.2. O alerta com 2 ou mais `agentes` é um **cruzamento entre disciplinas**, que é o diferencial do produto.
4.3. A nota I-PASS (`NotaIPASS`) tem estes campos:
   - `gravidade_geral`: gravidade do paciente;
   - `resumo`: resumo do quadro;
   - `acoes`: cada ação aponta para um `alerta_id`, então herda as fontes do alerta;
   - `contingencias`: o que fazer se piorar;
   - `sintese_receptor`: fica vazio, para quem recebe o plantão.
4.4. A nota entra no prontuário como `Registro` do tipo `passagem` com `status="rascunho"`. Só o médico assina.

## 5. Registros e transcrição
5.1. `POST /pacientes/{id}/registros` cria o registro em memória (some quando o backend reinicia).
5.2. O texto ditado vira um `Registro` do tipo `evolucao` com `status="rascunho"`.
5.3. Depois de criar o registro, a revisão roda de novo.

## 6. Demo e dados
6.1. Só são usados dados **sintéticos**. Nenhum dado real entra no repositório nem nos prompts.
6.2. **Roteiro do pitch:** prontuário do leito 3 → "Revisão da equipe" → alerta "Insulina mantida com o paciente em jejum para endoscopia" (Farmácia + Nutrição) → o clique acende a prescrição e a evolução de origem → a nota de passagem aparece pronta.
6.3. **Decidido (2026-11-28): o caso da demo é "insulina mantida com o paciente em jejum para endoscopia".** O `data/pacientes/leito3.json`, o `data/mocks/achados.json` e o `sintese.RESPOSTA_FIXA` ainda trazem o caso antigo (hipocalemia com furosemida) e precisam ser atualizados. O leito 3 precisa ter, no mínimo:
   - uma **prescrição** com insulina em horário fixo (ex.: "Insulina NPH 10 UI SC às 7h");
   - uma **evolução** com jejum para endoscopia (ex.: "Jejum a partir de 0h para EDA");
   - de preferência, um registro de **nutrição** ou **enfermagem** que confirme o jejum, para que o alerta cite fontes de dias ou disciplinas diferentes.
   O alerta esperado tem `agentes: ["farmacia", "nutricao"]`.
6.4. Os prontuários de avaliação devem conter **erros plantados e documentados**, para medir quantos são achados e quantos alarmes falsos aparecem.
