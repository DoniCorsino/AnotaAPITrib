"""Auditoria de uma pasta de XMLs: quantas notas batem e onde estão as divergências."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

from .auditor import auditar


def auditar_pasta(pasta: str | Path, *, regime: str | None = None) -> dict:
    """Audita todo `*.xml` da pasta (e subpastas). Um XML ilegível não derruba o lote: vira `erro`."""
    pasta = Path(pasta)
    arquivos = sorted(pasta.rglob("*.xml"))
    notas, por_campo, por_tipo = [], Counter(), Counter()
    for arquivo in arquivos:
        nome = str(arquivo.relative_to(pasta))
        try:
            relatorio = auditar(arquivo.read_bytes(), regime=regime)
        except (LookupError, TypeError, ValueError, ET.ParseError, OSError) as erro:
            notas.append({"arquivo": nome, "situacao": "erro", "erro": str(erro), "achados": []})
            continue
        divergentes = [a for a in relatorio.achados if a.tipo in ("conta", "regra")]
        avisos = [a for a in relatorio.achados if a.tipo == "aviso"]
        for a in relatorio.achados:
            por_tipo[a.tipo] += 1
            por_campo[(a.tipo, a.campo)] += 1
        notas.append(
            {
                "arquivo": nome,
                "chave": relatorio.chave,
                "situacao": "divergente" if divergentes else "ok",
                "avisos": len(avisos),
                "achados": [
                    {
                        "tipo": a.tipo,
                        "item": a.item,
                        "campo": a.campo,
                        "nota": str(a.nota) if a.nota is not None else None,
                        "esperado": str(a.esperado) if a.esperado is not None else None,
                        "detalhe": a.detalhe,
                    }
                    for a in relatorio.achados
                ],
            }
        )
    total = len(notas)
    situacoes = Counter(n["situacao"] for n in notas)
    return {
        "pasta": str(pasta),
        "total": total,
        "ok": situacoes["ok"],
        "divergentes": situacoes["divergente"],
        "erros": situacoes["erro"],
        "percentual_ok": round(100 * situacoes["ok"] / total, 1) if total else None,
        "achados_por_tipo": dict(por_tipo),
        "campos_mais_frequentes": [
            {"tipo": t, "campo": c, "quantidade": q} for (t, c), q in por_campo.most_common(15)
        ],
        "notas": notas,
    }


def resumo_texto(lote: dict) -> str:
    """Resumo para ler no terminal."""
    linhas = [
        f"Pasta: {lote['pasta']}",
        f"Notas: {lote['total']}  |  ok: {lote['ok']}  |  divergentes: {lote['divergentes']}  |  erro de leitura: {lote['erros']}",
    ]
    if lote["percentual_ok"] is not None:
        linhas.append(f"Bateram: {lote['percentual_ok']}%")
    if lote["campos_mais_frequentes"]:
        linhas.append("\nCampos com mais achados:")
        linhas += [f"  {c['quantidade']:>4}  {c['tipo']:<6} {c['campo']}" for c in lote["campos_mais_frequentes"]]
    for nota in lote["notas"]:
        if nota["situacao"] == "ok":
            continue
        linhas.append(f"\n[{nota['situacao']}] {nota['arquivo']}")
        if nota["situacao"] == "erro":
            linhas.append(f"  {nota['erro']}")
        for a in nota["achados"]:
            if a["tipo"] == "aviso":
                continue
            item = f"item {a['item']} " if a["item"] else ""
            linhas.append(f"  {a['tipo']:<5} {item}{a['campo']}: nota {a['nota']}, esperado {a['esperado']}  {a['detalhe']}")
    return "\n".join(linhas)
