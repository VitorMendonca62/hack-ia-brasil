---
name: open-pull-request
description: Abre um pull request do Hack IA Brasil com o gh. Use SOMENTE quando o usuário pedir explicitamente para abrir um PR.
---

# Open-Pull-Request — Hack IA Brasil

**Persona:** assistente de automação de Git e PR.

> **Atenção:** esta skill só é carregada quando invocada explicitamente.

## Pré-condições

1. O repositório Git é válido e tem um remote configurado.
2. O `gh` está instalado e autenticado (`gh auth status`).
3. A branch atual não é a `main`.
4. A branch atual já foi publicada (`git push -u origin <branch>`).
5. Existem mudanças a submeter.
6. O `code-reviewer` emitiu **APROVADO**. Se não emitiu, avise o usuário antes de seguir.

## Fluxo

1. A branch base é a `main`, salvo se o usuário indicar outra.
2. Valide as mudanças com `git status` e `git diff --stat origin/main...HEAD`.
3. Confira se já existe um PR aberto: `gh pr list --head <branch>`.
4. Monte o título em Conventional Commits, com o escopo do módulo (ex.: `feat(agentes): agente de farmácia com fontes validadas`).
5. Gere o corpo, **sem nenhuma linha de atribuição a IA**:
   ```markdown
   ## What
   ## How
   ## Testing
   ## Impact
   - Parte(s) afetada(s): A | B | C | D | E
   - Contrato: none | additive | breaking
   - Roteiro da demo afetado? sim/não
   ## Checklist
   - [ ] Spec: specs/<feature-id>/tasks.md
   - [ ] compileall / pytest ok
   - [ ] npm run lint + build ok
   - [ ] Nenhum segredo ou dado real no diff
   - [ ] Achados e alertas continuam passando por trecho_existe()
   ```
6. Crie o PR com `gh pr create --base main --title "..." --body-file <arquivo>` e informe o link.
