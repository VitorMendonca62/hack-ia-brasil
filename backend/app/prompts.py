from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "prompts"


def carregar_prompt(nome: str) -> str:
    return (PASTA / f"{nome}.md").read_text(encoding="utf-8").strip()


PROMPT_ASSISTENTE = carregar_prompt("assistente")
PROMPT_RESUMO = carregar_prompt("resumo")
ENFERMAGEM = carregar_prompt("enfermagem")
SYSTEM_PROMPT = PROMPT_ASSISTENTE
