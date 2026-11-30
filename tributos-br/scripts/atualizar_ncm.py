"""NCM vigentes (API pública do Portal Único Siscomex) -> tributos_br/dados/ncm.csv.

    python scripts/atualizar_ncm.py [nomenclatura.json]

Só entram os códigos de 8 dígitos. O JSON traz a data de início de cada NCM e o ato que a criou; o Siscomex
publica só o que está vigente, então um NCM revogado some do arquivo na atualização seguinte.
"""

import csv
import json
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path

URL = "https://portalunico.siscomex.gov.br/classif/api/publico/nomenclatura/download/json"
DADOS = Path(__file__).resolve().parent.parent / "tributos_br" / "dados"


def baixar() -> bytes:
    pedido = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(pedido, timeout=120) as resposta:
        return resposta.read()


def _data(texto: str) -> str:
    return datetime.strptime(texto, "%d/%m/%Y").date().isoformat()


def linhas(dados: dict):
    """(ncm, descrição, início ISO) dos NCM de 8 dígitos ainda vigentes."""
    for item in dados["Nomenclaturas"]:
        ncm = item["Codigo"].replace(".", "").strip()
        if len(ncm) == 8 and ncm.isdigit() and item["Data_Fim"] == "31/12/9999":
            yield ncm, re.sub(r"^[-\s]+", "", item["Descricao"]), _data(item["Data_Inicio"])


def main():
    conteudo = Path(sys.argv[1]).read_bytes() if len(sys.argv) > 1 else baixar()
    dados = json.loads(conteudo)
    vistos = {ncm: (descricao, inicio) for ncm, descricao, inicio in linhas(dados)}
    with (DADOS / "ncm.csv").open("w", encoding="utf-8", newline="") as f:
        escritor = csv.writer(f, lineterminator="\n")
        escritor.writerow(["ncm", "descricao", "inicio"])
        for ncm in sorted(vistos):
            escritor.writerow([ncm, *vistos[ncm]])
    (DADOS / "ncm_fonte.txt").write_text(
        f"{dados['Data_Ultima_Atualizacao_NCM']} | {dados['Ato']} | {URL}\n", encoding="utf-8"
    )
    print(f"{len(vistos)} NCM gravados ({dados['Data_Ultima_Atualizacao_NCM']}, {dados['Ato']})")


if __name__ == "__main__":
    main()
