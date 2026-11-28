# 02 — Regras de negócio

> Resumo das regras espalhadas pelo `AGENTS.md` e pelas tasks. Em caso de divergência, vale o `AGENTS.md`.

## 1. Fontes
1.1. Todo achado traz `fontes: [{registro_id, trecho}]`.
1.2. `trecho_existe` ignora maiúsculas e espaços repetidos, e o trecho precisa estar contido no texto do registro.
1.3. Fonte inválida é removida. Achado sem nenhuma fonte é descartado e conta em `descartados`.
1.4. Nas fontes do alerta, quem faz a união é o código, nunca o modelo.

## 2. Agentes
2.1. São 4 agentes (clínico, enfermagem, farmácia e nutrição), com no máximo 3 achados cada.
2.2. Os registros do tipo `passagem` não entram no prompt.
2.3. Os ids são gerados pelo código: `farmacia-1`, `farmacia-2`...
2.4. Os prompts não citam os riscos do gabarito; os critérios são gerais. Se um caso falhar, ajuste o critério, nunca o gabarito.

## 3. Síntese e nota
3.1. Cada achado entra em no máximo um grupo. Os alertas recebem ids `AL-1`, `AL-2`... em ordem de gravidade.
3.2. Cada ação da nota aponta para um alerta que existe; ação sem alerta é descartada.
3.3. `sintese_receptor` é sempre `""`.
3.4. A nota entra como registro `passagem`, com `status: "rascunho"` e `autor: "Equipe de IA"`. Ela substitui o rascunho anterior. Notas assinadas nunca são apagadas.
3.5. Assinar muda o status para `"assinado"` e o autor para "Assinado por Dr. Ricardo Lima" com a hora. Só vale para o tipo `passagem`.

## 4. Gabarito (só para testar)
Está no `AGENTS.md`: no leito 3, insulina com jejum, creatinina com metformina e cetoprofeno, e clonazepam com desorientação. O leito 5 é o controle.
