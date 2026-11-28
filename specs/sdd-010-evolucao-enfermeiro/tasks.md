# Task: Rascunhar a evolução de enfermagem das 24 horas por voz, por sistemas, com checagem do que faltou

- **Slug:** evolucao-enfermeiro
- **Parte do time:** B (agente e prompts); usa funções do A sem editá-las
- **Autor do plano:** Code-Planner (SDD)
- **Data:** 2026-11-28
- **Status:** ready
- **Versão-alvo:** 0.3.0
- **Tipo de mudança:** feature
- **Impacto no contrato:** none (a evolução é um `Registro` do tipo `enfermagem` em rascunho; o "faltou registrar" volta no texto da tool)

> O template da skill ainda fala dos 4 agentes e dos `docs/01-04`. O `AGENTS.md` vale mais, então a rastreabilidade aponta para o `AGENTS.md`, para o `docs/05` e para a norma do Cofen que define a evolução de enfermagem.

## 1. Contexto e Motivação
- A Resolução Cofen 514/2016 (Guia de Recomendações para Registro de Enfermagem) separa dois registros:
  - a **anotação**, que é de toda a equipe, pontual e com dados brutos;
  - a **evolução**, que é privativa do enfermeiro, diária, cobre as últimas 24 horas, analisa os dados e é discriminada por sistemas.
  
  A Resolução 736/2024 põe a evolução como a 5ª etapa do Processo de Enfermagem.
- Hoje o `registrar_evolucao` da task 002 transforma o ditado num registro pontual, ou seja, numa anotação. Não existe a evolução das 24 horas que o enfermeiro escreve e assina.
- Decisão do time (Sâmia, 28/11): quem dita a evolução no produto é o **enfermeiro**.
- Proposta: o enfermeiro dita a evolução, e o agente junta o ditado com os registros das últimas 24 horas. O resultado é um rascunho por sistemas, com o código apontando o que a norma pede e não foi registrado ("faltou registrar"). O enfermeiro completa e assina.
- Rastreabilidade: `AGENTS.md` › "O produto" item 1, Regras 1–4, "O agente (B)"; `docs/05` §3.1, §5.2 e §12.3; Cofen 514/2016 §8 (Evolução de Enfermagem) e §7.1 (regras de forma); Cofen 736/2024 art. 4º.

## 2. Escopo
**Inclui**
- `backend/app/evolucao.py` (novo, B), sem rota HTTP:
  - `rascunhar(paciente_id, enfermeiro_id, ditado)`;
  - a checagem `faltas(secoes, texto)`.
- `backend/prompts/evolucao.md` (novo, B): o prompt da evolução por sistemas, com fontes.
- Uma tool nova em `ferramentas.py` (B), `rascunhar_evolucao(paciente_id)`, como um wrapper de poucas linhas sobre o `evolucao.rascunhar`.
- No `assistente.md` (B): quando o enfermeiro pede "a evolução" ou "a evolução do dia", o agente usa `rascunhar_evolucao`; um registro pontual continua indo para `registrar_evolucao`.
- `backend/tests/test_evolucao.py` (novo), que roda sem internet.

**Exclui**
- O diagnóstico de enfermagem (NANDA/CIPE) e o número do Coren: ficam no pitch. Os dados são fictícios e não há cadastro de Coren.
- O perfil técnico × enfermeiro: todos os cadastrados em `enfermeiros.json` são enfermeiros, então não há checagem de papel.
- A tela: o `RespostaVoz` (task 006) mostra o texto da tool, que inclui o "faltou registrar", e o prontuário mostra o rascunho.
- Qualquer mudança em `contrato.py`, `prontuario.py`, `enfermeiros.py` ou `main.py` (A).
- O cache de demo (task 008). O prefixo `voz_` serve para ele.

## 3. Impacto Arquitetural
| Arquivo | Dono | O que muda |
|---|---|---|
| `backend/app/evolucao.py` | B (**novo**; pedir ao A para pôr na tabela de donos) | montagem, validação e checagem |
| `backend/prompts/evolucao.md` | B (**novo**) | prompt por sistemas |
| `backend/app/ferramentas.py` | B (task 002) | + tool `rascunhar_evolucao` |
| `backend/prompts/assistente.md` | B (task 002) | + quando usar a tool nova |
| `backend/tests/test_evolucao.py` | B (**novo**) | testes |

Usa sem editar:
- do A: `prontuario.paciente`, `registros`, `adicionar_registro`, `fontes_validas` e `enfermeiros.enfermeiro`;
- do B: `llm.gerar_json_async` e `prompts.carregar_prompt`.

```
 enfermeiro: "evolução do leito 3: consciente, orientado, PA 130 por 80 ..."
        │ /voz → assistente (B) → tool rascunhar_evolucao(paciente_id)
        ▼
 evolucao.rascunhar(paciente_id, enfermeiro_id da sessão, ditado = transcrição)
        │ contexto = registros dos dias (dia_internacao - 1) e dia_internacao, sem "passagem"
        │ bruto = llm.gerar_json_async(evolucao.md + contexto + ditado, EvolucaoModelo)
        │ cada seção: fontes_validas(registro ou "AUDIO-DITADO"); seção sem fonte válida → vazia
        │ texto = montado pelo código, na ordem fixa dos sistemas
        │ lista = faltas(seções, texto)            ← código, não modelo
        ▼
 Registro{tipo: "enfermagem", status: "rascunho", autor: nome da sessão, texto + "\n\nDitado: ..."}
 tool devolve: "Rascunhou EN-4. Faltou registrar: ..."  (artifact = Registro)
        ▼
 enfermeiro completa por voz (nova chamada) ou assina (/assinar, A)
```

**Mock vs. real:** o LLM é real em execução e falso nos testes. A checagem é determinística, sem LLM.

## 4. Contratos e Interfaces
Nenhum modelo novo em `contrato.py`.

### 4.1. Schema do modelo (local ao `evolucao.py`)
```
FonteModelo{registro_id: str, trecho: str}
SecaoModelo{texto: str, fontes: [FonteModelo]}       // texto "" quando não há dado
EvolucaoModelo{neurologico, respiratorio, circulatorio, nutricional_digestivo,
               locomotor_pele, geniturinario_eliminacoes, dispositivos,
               cuidados_prestados, intercorrencias, problemas_24h: SecaoModelo}
```
Todos os campos são obrigatórios, porque o modo estrito do `with_structured_output` exige isso.

### 4.2. Funções
```
SISTEMAS = [("neurologico", "Neurológico"), ("respiratorio", "Respiratório"),
            ("circulatorio", "Circulatório"), ("nutricional_digestivo", "Nutricional e digestivo"),
            ("locomotor_pele", "Locomotor e pele"), ("geniturinario_eliminacoes", "Geniturinário e eliminações"),
            ("dispositivos", "Dispositivos"), ("cuidados_prestados", "Cuidados prestados"),
            ("intercorrencias", "Intercorrências"), ("problemas_24h", "Problemas para as próximas 24h")]

async def rascunhar(paciente_id, enfermeiro_id, ditado) -> tuple[Registro, list[str]]
    p = paciente(paciente_id); autor = enfermeiro(enfermeiro_id).nome
    ditado vazio → ValueError("Não há ditado para a evolução")
    contexto = [r for r in registros(paciente_id)
                if r.tipo != "passagem" and r.dia >= p.dia_internacao - 1]
    bruto = await llm.gerar_json_async(montar_prompt(p, contexto, ditado), EvolucaoModelo)
    secoes = {}
    para cada (campo, rotulo) em SISTEMAS:
        s = bruto[campo]
        fontes = [Fonte("AUDIO-DITADO" se f.registro_id começa com "ditado"/"audio" (qualquer caixa)
                        senão f.registro_id, f.trecho) for f in s.fontes]
        secoes[campo] = s.texto.strip() if s.texto.strip() and fontes_validas(paciente_id, fontes, ditado) else ""
    texto = f"Dia {p.dia_internacao} de internação.\n" + linhas "Rótulo: texto" das seções não vazias
            + f"\n\nDitado: {ditado}"
    registro = adicionar_registro(paciente_id, {tipo: "enfermagem", status: "rascunho",
                                  dia: p.dia_internacao, hora: HH:MM, autor, texto})
    return registro, faltas(secoes, texto)

def faltas(secoes, texto) -> list[str]          # determinística, Cofen 514/2016
    1. cada sistema dos 6 primeiros vazio → "Sem registro do <rótulo>"
    2. circulatório ou respiratório sem número → "Sinais vitais sem valor (Cofen pede valores exatos)"
    3. termos genéricos (normotens*, normocárdic*, "sinais vitais estáveis", "SSVV estáveis") → "Troque '<termo>' pelo valor medido"
    4. termos de valor (\bbem\b, \bmal\b, \bmuito\b, \bpouco\b) na parte gerada (antes de "Ditado:") → "Evite '<termo>': descreva o que foi observado"
    5. dispositivos vazio → "Sem registro de dispositivos (ou 'sem dispositivos')"
    sem repetição, na ordem acima
```

Sobre as fontes:
- A seção que o modelo escreve sem fonte válida **some**. Ela não é inventada; vira uma falta (regra 1 do `AGENTS.md`).
- As fontes **não** são gravadas no `Registro`, porque o contrato não tem esse campo. Elas servem só para impedir o modelo de escrever o que não foi dito nem registrado.
- `AUDIO-DITADO` usa a regra de áudio que já existe no `fontes_validas`: o trecho é conferido contra o ditado.

### 4.3. Tool (`ferramentas.py`, segue o padrão do `sdd-002` §4.2)
```
@tool(response_format="content_and_artifact")
async def rascunhar_evolucao(paciente_id: str, config: RunnableConfig):
    """Rascunha a evolução de enfermagem das últimas 24 horas, por sistemas, a partir do que o enfermeiro ditou."""
    sessao = config["configurable"]
    try: registro, lista = await evolucao.rascunhar(paciente_id, sessao["enfermeiro_id"], sessao["transcricao"])
    except (ValueError, HTTPException) as e: return f"Não foi possível rascunhar: {detalhe}", None
    texto = f"Rascunhou {registro.id} em rascunho."
    if lista: texto += " Faltou registrar: " + "; ".join(lista) + "."
    return texto, registro
```
O `assistente.responder` da task 002 já põe em `RespostaVoz.registros` os `Registro` vindos das tools. Esta tool só precisa entrar na mesma lista que o `registrar_evolucao` (uma linha no `montar_resposta`).

### 4.4. Prompt (`evolucao.md`)
- **Papel:** um enfermeiro assistencial que escreve a **evolução de enfermagem** do dia (últimas 24 horas), privativa do enfermeiro, para ficar no prontuário.
- **Entrada:** o paciente, os registros de ontem e de hoje (no formato `[ID | tipo | Dia N HH:MM | autor] texto`) e o ditado.
- **Para cada sistema:**
  - escrever 1 ou 2 frases, só com o que foi ditado ou registrado nas últimas 24 horas;
  - usar termos técnicos e valores exatos;
  - descrever eliminações e dispositivos com tipo, quantidade e aspecto quando houver;
  - deixar `texto: ""` quando não houver dado, sem preencher com "sem alterações" e sem inferir.
- **Intercorrências e problemas para as próximas 24 horas:** só o que aparece no ditado ou nos registros, cruzando a prescrição vigente com o que a enfermagem e a nutrição registraram. Os critérios saem do `enfermagem.md`, lidos do arquivo.
- **Fontes:** o `registro_id` exato ou `DITADO`; o `trecho` é copiado letra por letra, com 3 a 15 palavras.
- **Proibido:** citar qualquer caso do gabarito, inventar valor de sinal vital, usar termos de valor ("bem", "pouco") e jargão de IA.

### 4.5. Rotas
Nenhuma rota nova. A evolução entra pelo `POST /voz` e pelo `POST /voz/texto` (task 002), e é assinada pelo `POST /pacientes/{id}/registros/{rid}/assinar` (task 001).

## 5. Regras de Negócio Aplicáveis
| # | Regra atual | Comportamento após a mudança | Origem |
|---|---|---|---|
| 1 | Sem fonte, sem frase | Seção sem fonte válida (registro ou ditado) não entra no texto e vira falta | `AGENTS.md` Regra 1 |
| 2 | Humano no circuito | Evolução nasce em rascunho; só vale após `/assinar` pelo enfermeiro | `AGENTS.md` Regra 2; Cofen 514/2016 §8.1 (privativa do enfermeiro) |
| 3 | Identidade pelo código | Autor = nome do `enfermeiro_id` da sessão | `AGENTS.md` Regra 3 |
| 4 | Ditado não ganha coisa nova | Texto gerado + "Ditado: <transcrição>" no fim | `docs/05` §12.3 |
| 5 | Evolução por sistemas, 24h | Seções fixas na ordem dos sistemas; contexto = ontem e hoje | Cofen 514/2016 §8 |
| 6 | Valores exatos, sem termos de valor | Checagem em código aponta "normotenso", "bem", "pouco" etc. | Cofen 514/2016 §7.1 |
| 7 | Refazer quando o estado muda | Uma nova evolução cria um novo rascunho, e a hora fica no registro | Cofen 514/2016 §8.1 |
| 8 | Nada de fingir | `evolucao.md` sem os termos do gabarito (teste com `grep`) | `AGENTS.md` Regra 4 |

## 6. Critérios de Aceitação
- **Demo (passo 1, versão enfermeiro):** a Paula dita "evolução do leito 3: consciente, desorientado de madrugada, PA 130 por 80, FC 88, diurese de 300 ml no turno, acesso venoso em braço esquerdo". O resultado esperado:
  - EN-n em rascunho, com as seções neurológico, circulatório, geniturinário e dispositivos;
  - "Faltou registrar" apontando pelo menos o respiratório, o nutricional e o locomotor;
  - nenhum valor que não tenha sido ditado ou registrado.
- **Desempenho:** < 10 s pelo `/voz/texto`, com 1 chamada do agente, 1 `gerar_json_async` e a resposta final. O contexto de 2 dias do leito 3 tem menos de 1,5 mil tokens.
- **Custo:** cerca de 3 chamadas e 6 mil tokens por evolução, com o `OPENAI_MODEL` do `.env`.
- **Fontes:** nenhuma seção entra no texto sem fonte válida.
- **Observabilidade:** `logging` com, por paciente, as seções mantidas, as descartadas e o número de faltas. Nunca logar o ditado inteiro.
- **Fallback:** se a OpenAI falhar, o `LLMIndisponivel` vira 502/503/504 e nada é gravado. O enfermeiro ainda pode usar o `registrar_evolucao`, a anotação pontual.

## 7. Plano de Testes
**Unit (`backend/tests/test_evolucao.py`)**, com `llm.gerar_json_async` falso e `prontuario.carregar()` antes de cada teste:
- seções com fonte válida entram, na ordem fixa; seção com trecho inventado some e vira "Sem registro do <rótulo>";
- fonte `DITADO`/`ditado`/`AUDIO` vale só se o trecho estiver no ditado;
- o texto começa com "Dia N de internação." e termina com "Ditado: <ditado>"; o registro é `enfermagem`, em rascunho, com o autor da sessão;
- contexto: o prompt contém registros de ontem e de hoje e não contém os do dia 1 (leito 3, dia 3) nem registros `passagem`;
- `faltas`: os 6 sistemas vazios; circulatório sem número → sinais vitais; "normotenso" → troca pelo valor; "bem" na parte gerada → aviso; "bem" só no ditado → sem aviso; dispositivos vazio → aviso;
- ditado vazio → `ValueError`, sem nada gravado; paciente ou enfermeiro inexistente → 404, sem nada gravado;
- `evolucao.md` sem insulina, jejum, NPH, creatinina, metformina, cetoprofeno, clonazepam ou endoscopia.

**Tool (`test_ferramentas.py` do B):** `rascunhar_evolucao` devolve o texto com "Faltou registrar" e o `Registro` como artifact; um erro vira texto.

**Avaliação (com chave, manual):** a frase do critério da seção 6 três vezes. Anotar as seções inventadas (o esperado é 0), as faltas corretas e as faltas indevidas.

**Smoke manual:** a mesma frase pelo `/voz/texto`, depois `/assinar` pelo `/docs`.

**Checagens:** `uv run pytest`, `uv run ruff check .` e `uv run ruff format --check .`.

## 8. Dependências e Riscos
| # | Risco | Probabilidade | Impacto | Mitigação |
|---|---|---|---|---|
| R1 | A task 002 (`ferramentas.py`, `assistente.py`, `llm.gerar_json_async`) ainda não está na `main` | certa | médio | O núcleo fica num módulo à parte (`evolucao.py`), testável sozinho. A tool e a linha no `assistente.md` entram depois do merge da 002, num commit pequeno, sem conflito |
| R2 | O modelo preenche a seção com "sem alterações" ou um valor inventado | média | alto | Fonte obrigatória por seção, validada em código; seção sem fonte some. Prompt proíbe "sem alterações" |
| R3 | A checagem de termos de valor dá falso positivo ("bem" em "também") | média | baixo | Regex com `\b` e só na parte gerada, não no ditado |
| R4 | O agente confunde anotação (`registrar_evolucao`) com evolução (`rascunhar_evolucao`) | média | médio | Docstrings distintas e regra explícita no `assistente.md` ("evolução", "evolução do dia" → a nova); testar com 3 frases |
| R5 | A evolução não está no roteiro de demo do `AGENTS.md` | certa | baixo | É incremento do passo 1. Se o tempo apertar, a demo segue com a anotação. Avisar a Gabi para decidir se entra no palco |
| R6 | Termos clínicos do ditado (ex.: "AVP", "MSE") falham na transcrição | média | baixo | O vocabulário da transcrição (task 002) já inclui o prontuário; a tela mostra a transcrição |
| R7 | O dono do `evolucao.py` não está na tabela | certa | baixo | Pedir ao A para incluir como B no `AGENTS.md` |

Sem dependência nova.

## 9. Perguntas em Aberto (bloqueantes)
Nenhuma bloqueante. Para confirmar no grupo, já com a decisão padrão deste plano:
- A evolução entra no roteiro do palco ou fica só no pitch? Padrão: entra como variação do passo 1, se a 002 estiver pronta às 14:30.
- Dono do `evolucao.py`: padrão = B.

## 10. Checklist de Conformidade
- [x] Todas as decisões citam o `AGENTS.md`, o `docs/05` ou a norma do Cofen (os `docs/01-04` não valem mais).
- [x] Nenhum código de produção foi escrito.
- [x] A seção 6 foi preenchida de verdade.
- [x] Nenhuma mudança de contrato ("Impacto no contrato: none").
- [x] A regra `{registro_id, trecho}` foi preservada (seção sem fonte válida sai).
- [x] Sem dados reais e sem exposição da chave.
- [x] Os donos dos arquivos tocados foram identificados.
- [x] As perguntas em aberto foram esgotadas.
