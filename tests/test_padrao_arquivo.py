"""Confere o molde de arquivo de docs/padrao-de-codigo.md em todo .py de app/."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent / "app"
ARQUIVOS = sorted(p for p in RAIZ.rglob("*.py") if "__pycache__" not in p.parts)

# Arquivos que fogem do molde de propósito. Cada um com o motivo.
EXCECOES: dict[str, str] = {
    "main.py": "`app = FastAPI(lifespan=ciclo_de_vida)` precisa da função definida antes",
    "auditoria/auditoria.py": "`_Auditoria` é classe de trabalho com estado e usa os helpers `_no`, `_txt`... definidos antes dela",
}


def problemas(codigo: str, e_init: bool = False) -> list[str]:
    """Devolve as violações do molde em um texto de arquivo Python."""
    arvore = ast.parse(codigo)
    achados: list[str] = []
    corpo = arvore.body

    if ast.get_docstring(arvore) is None:
        achados.append("sem docstring de módulo")
    if e_init:
        return achados

    resto = corpo[1:] if ast.get_docstring(arvore) is not None else corpo
    primeiro = resto[0] if resto else None
    if not (isinstance(primeiro, ast.ImportFrom) and primeiro.module == "__future__"):
        achados.append("`from __future__ import annotations` não vem logo depois da docstring")

    viu_funcao = False
    for no in resto:
        if isinstance(no, ast.FunctionDef | ast.AsyncFunctionDef):
            viu_funcao = True
        elif viu_funcao and isinstance(no, ast.ClassDef):
            achados.append(f"classe `{no.name}` (linha {no.lineno}) depois de função")
        elif viu_funcao and isinstance(no, ast.Assign | ast.AnnAssign):
            achados.append(f"constante na linha {no.lineno} depois de função")
    return achados


@pytest.mark.parametrize("arquivo", ARQUIVOS, ids=lambda p: p.relative_to(RAIZ).as_posix())
def test_arquivo_segue_o_molde(arquivo: Path):
    chave = arquivo.relative_to(RAIZ).as_posix()
    if chave in EXCECOES:
        pytest.skip(EXCECOES[chave])
    achados = problemas(arquivo.read_text(encoding="utf-8"), e_init=arquivo.name == "__init__.py")
    assert not achados, f"{chave}: " + "; ".join(achados)


def test_detecta_arquivo_fora_do_molde():
    fora = 'import os\n\ndef f():\n    pass\n\nX = 1\n\nclass C:\n    pass\n'
    achados = problemas(fora)
    assert any("docstring" in a for a in achados)
    assert any("__future__" in a for a in achados)
    assert any("constante" in a for a in achados)
    assert any("classe" in a for a in achados)


def test_aceita_arquivo_dentro_do_molde():
    dentro = '"""Modelo."""\n\nfrom __future__ import annotations\n\nX = 1\n\n\nclass C:\n    pass\n\n\ndef f():\n    pass\n'
    assert problemas(dentro) == []
