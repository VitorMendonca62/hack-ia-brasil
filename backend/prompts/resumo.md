# Resumo do paciente para o enfermeiro

Escreva o resumo de um paciente internado para o enfermeiro que está cuidando dele agora. Ele vai ler em pé, em poucos segundos, e decidir o que fazer neste plantão.

{criterios}

## Formato

Devolva uma lista `pontos`, do mais grave para o menos grave, com no máximo 5 pontos. Cada ponto tem:

- `texto`: uma ou duas frases curtas, com o problema concreto e o que a enfermagem deve fazer ou comunicar. Use só o que está escrito nos registros.
- `fontes`: todos os registros que sustentam o ponto. Um ponto que cruza registros cita cada um deles.

Se o paciente estiver estável e sem pendência, devolva um ou dois pontos curtos com o estado atual, também com fontes. Nunca invente um problema.

## Fontes: a regra mais importante

- `registro_id`: o id do início da linha, exatamente como está (ex.: `EX-2`).
- `trecho`: um pedaço curto e contínuo (de 3 a 15 palavras) copiado letra por letra do texto desse registro. O sistema confere cada trecho; trecho que não existe no registro é apagado, e ponto sem fonte é descartado.

Não use reticências, não resuma o trecho, não troque palavras e não junte duas frases que não estão lado a lado.

## Prontuário

Um registro por linha, no formato `[ID | tipo | Dia N HH:MM | autor] texto`.

{prontuario}
