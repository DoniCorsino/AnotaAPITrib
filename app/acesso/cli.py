"""Gestão de chaves pela linha de comando: criar-chave, listar-chaves, revogar-chave.

Camada: Acesso. Responde: como o operador cria, lista e revoga chaves.
Uso: python -m app.acesso.cli criar-chave <nome> [--ambiente prod|hml]
"""

from __future__ import annotations

import argparse
import sys

from app.acesso import armazenamento, chaves


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.acesso.cli", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="comando", required=True)

    criar = sub.add_parser("criar-chave", help="gera uma chave e imprime o valor uma única vez")
    criar.add_argument("nome")
    criar.add_argument("--ambiente", default="prod", choices=chaves.AMBIENTES)

    sub.add_parser("listar-chaves", help="lista nome, prefixo, situação e data (sem o valor)")

    revogar = sub.add_parser("revogar-chave", help="marca a chave como revogada pelo nome")
    revogar.add_argument("nome")

    args = parser.parse_args(argv)
    try:
        if args.comando == "criar-chave":
            if not chaves.nome_valido(args.nome):
                raise ValueError("nome inválido: use letras, números, ponto, traço ou sublinhado")
            valor = chaves.gerar(args.ambiente)
            armazenamento.criar(args.nome, chaves.hash_de(valor), chaves.prefixo_de(valor))
            print(f"Chave criada para {args.nome!r}. Guarde o valor agora; ele não será mostrado de novo:")
            print(valor)
            return 0
        if args.comando == "listar-chaves":
            for linha in armazenamento.listar():
                print(f"{linha['nome']}\t{linha['prefixo']}\t{linha['situacao']}\t{linha['criada_em']}")
            return 0
        if not armazenamento.revogar(args.nome):
            print(f"Não há chave com o nome {args.nome!r}.", file=sys.stderr)
            return 1
        print(f"Chave {args.nome!r} revogada.")
        return 0
    except ValueError as erro:
        print(str(erro), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
