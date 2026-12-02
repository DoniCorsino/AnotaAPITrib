"""Converte o JSON da nota (dict) nos objetos Nota e Item."""

from __future__ import annotations

from datetime import date

from app.comum.dominio import Beneficio, Item, Nota, Participante


def nota_de_dict(dados: dict) -> Nota:
    itens = []
    for i in dados["itens"]:
        i = dict(i)
        if isinstance(i.get("beneficio"), dict):
            i["beneficio"] = Beneficio(**i["beneficio"])
        itens.append(Item(**i))
    extras = {k: dados[k] for k in ("consumidor_final", "metodo_difal", "finalidade", "icms_previsto") if k in dados}
    if "data" in dados:
        extras["data"] = date.fromisoformat(dados["data"])
    return Nota(Participante(**dados["emitente"]), Participante(**dados["destinatario"]), itens, **extras)
