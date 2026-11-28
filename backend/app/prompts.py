from pathlib import Path

PASTA = Path(__file__).resolve().parent.parent / "prompts"


def carregar_prompt(nome: str) -> str:
    return (PASTA / f"{nome}.md").read_text(encoding="utf-8").strip()


SYSTEM_PROMPT = carregar_prompt("clinico")
