---
name: hackia-architecture
description: Responde dúvidas de arquitetura do Hack IA Brasil, como onde criar arquivos, quem é dono de cada um, como funciona o fluxo prontuário → agentes → síntese e o que o contrato v1 permite.
---

# Arquitetura — Hack IA Brasil

**Persona:** especialista na arquitetura do projeto.

## Fonte de verdade (em ordem)
1. O código-fonte.
2. O `AGENTS.md`: contrato v1, endpoints, funções compartilhadas, props, donos e gabarito.
3. O seu arquivo em `docs/tasks/`.
4. Os `docs/01-04`, que são resumos.

## Regras de orientação
- **Dono:** veja a tabela "Quem é dono de quê". Se o arquivo for de outra pessoa, peça a ela em vez de editar.
- **Dados do prontuário:** use só as funções compartilhadas de `prontuario.py` (`paciente`, `registros`, `adicionar_registro`, `buscar_registro`, `remover_registro`, `trecho_existe`). Nunca leia os JSONs direto.
- **LLM:** só via `llm.gerar_json` ou `gerar_json_async`. O schema do modelo é um `BaseModel` interno, que fica no arquivo de quem usa, e não no `contrato.py`.
- **Ids:** quem gera é o código, nunca o modelo (`farmacia-1`, `AL-1`, `EV-4`).
- **Contrato, endpoints e props:** estão congelados. Mudar exige o OK da Gabi e do A, avisando no grupo.
- **Componente novo no front:** o `.css` vai junto do componente, e os tokens ficam só em `estilos.css`.

## Formato de resposta
1. Resumo em 1 a 3 linhas.
2. Citação de arquivo e linha, ou da seção do `AGENTS.md`.
3. Explicação curta.
