"""Nota em JSON -> cálculo; NF-e em XML -> auditoria. Arquivo ou '-' para stdin."""

from __future__ import annotations

import argparse
import json
import sys
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path

from .auditoria import auditar, auditar_pasta, resumo_texto
from .calculo import calcular
from .modelos import Beneficio, EntradaInvalida, Item, MonofasicoICMS, Nota, Participante


def _apontando(pointer: str, construir):
    """Chama `construir()` e, se a entrada for recusada, diz onde está o campo no JSON."""
    try:
        return construir()
    except EntradaInvalida as erro:
        erro.pointer = f"{pointer}/{erro.campo}" if erro.campo else pointer
        raise


def nota_de_dict(dados: dict) -> Nota:
    itens = []
    for n, i in enumerate(dados["itens"]):
        i = dict(i)
        if isinstance(i.get("beneficio"), dict):
            i["beneficio"] = Beneficio(**i["beneficio"])
        if isinstance(i.get("icms_monofasico"), dict):
            i["icms_monofasico"] = _apontando(
                f"#/itens/{n}/icms_monofasico", lambda i=i: MonofasicoICMS(**i["icms_monofasico"])
            )
        itens.append(_apontando(f"#/itens/{n}", lambda i=i: Item(**i)))
    extras = {k: dados[k] for k in ("consumidor_final", "metodo_difal", "finalidade", "icms_previsto") if k in dados}
    if "data" in dados:
        extras["data"] = date.fromisoformat(dados["data"])
    emitente = _apontando("#/emitente", lambda: Participante(**dados["emitente"]))
    destinatario = _apontando("#/destinatario", lambda: Participante(**dados["destinatario"]))
    return _apontando("#", lambda: Nota(emitente, destinatario, itens, **extras))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tributos-br", description=__doc__.splitlines()[0])
    parser.add_argument("arquivo", help="JSON da nota, XML da NF-e ou pasta de XMLs; '-' lê do stdin")
    parser.add_argument("--json", metavar="ARQUIVO", help="pasta de XMLs: grava o relatório completo em JSON")
    parser.add_argument("--regime", choices=["real", "presumido"], help="auditoria: regime quando o CRT é 3")
    args = parser.parse_args(argv)
    for fluxo in (sys.stdout, sys.stderr):  # o console do Windows (cp1252) não codifica "−", "×" e acentos raros
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")
    if args.arquivo != "-" and Path(args.arquivo).is_dir():
        lote = auditar_pasta(args.arquivo, regime=args.regime)
        print(resumo_texto(lote))
        if args.json:
            Path(args.json).write_text(json.dumps(lote, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0 if lote["total"] and not (lote["divergentes"] or lote["erros"]) else 3
    texto = sys.stdin.read() if args.arquivo == "-" else Path(args.arquivo).read_text(encoding="utf-8")
    try:
        if texto.lstrip().startswith("<"):
            relatorio = auditar(texto.encode("utf-8"), regime=args.regime)
            print(json.dumps(relatorio.como_dict(), ensure_ascii=False, indent=2))
            return 0 if relatorio.ok else 3
        resultado = calcular(nota_de_dict(json.loads(texto)))
    except (LookupError, TypeError, ValueError, ET.ParseError) as erro:
        print(json.dumps({"erro": str(erro)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(resultado.como_dict(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
