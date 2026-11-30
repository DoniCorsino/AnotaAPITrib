"""Auditoria do IBS/CBS no XML (NT 2025.002 v1.53) e auditoria de uma pasta de XMLs."""

from decimal import Decimal as D

from tests.nfe import item, nfe
from tributos_br.__main__ import main
from tributos_br.auditoria import auditar, auditar_pasta, resumo_texto


def achados(relatorio, tipo=None):
    return {(a.campo, a.item): (a.nota, a.esperado) for a in relatorio.achados if tipo in (None, a.tipo)}


def grupo(**g):
    """gIBSCBS da nota certa (base 744.15), com campos trocados."""
    base = {
        "vBC": "744.15",
        "gIBSUF": {"pIBSUF": "0.1000", "vIBSUF": "0.74"},
        "gIBSMun": {"pIBSMun": "0.0000", "vIBSMun": "0.00"},
        "vIBS": "0.74",
        "gCBS": {"pCBS": "0.9000", "vCBS": "6.70"},
    }
    base.update(g)
    return {"CST": "000", "cClassTrib": "000001", "gIBSCBS": base}


def test_nota_certa_do_ibscbs_nao_tem_achado():
    assert auditar(nfe(item(ibscbs=grupo()))).achados == []


def test_ibs_uf_errado():
    r = auditar(nfe(item(ibscbs=grupo(gIBSUF={"pIBSUF": "0.1000", "vIBSUF": "5.00"}, vIBS="5.00"))))
    assert achados(r, "conta") == {("vIBSUF", 1): (D("5.00"), D("0.74"))}


def test_cbs_errada():
    r = auditar(nfe(item(ibscbs=grupo(gCBS={"pCBS": "0.9000", "vCBS": "9.99"}))))
    assert achados(r, "conta") == {("vCBS", 1): (D("9.99"), D("6.70"))}


def test_vibs_diferente_da_soma_de_uf_e_municipio():
    r = auditar(nfe(item(ibscbs=grupo(vIBS="1.00"))))
    assert achados(r, "conta") == {("vIBS", 1): (D("1.00"), D("0.74"))}


def test_aliquota_efetiva_com_reducao_e_valor_sobre_a_efetiva():
    certo = grupo(
        gCBS={"pCBS": "0.9000", "gRed": {"pRedAliq": "60.00", "pAliqEfet": "0.3600"}, "vCBS": "2.68"},
    )
    assert achados(auditar(nfe(item(ibscbs=certo))), "conta") == {}
    errado = grupo(
        gCBS={"pCBS": "0.9000", "gRed": {"pRedAliq": "60.00", "pAliqEfet": "0.5000"}, "vCBS": "3.72"},
    )
    assert ("pAliqEfet (CBS)", 1) in achados(auditar(nfe(item(ibscbs=errado))), "conta")


def test_diferimento_abate_o_valor():
    dif = grupo(
        gIBSUF={"pIBSUF": "0.1000", "gDif": {"pDif": "100.00", "vDif": "0.74"}, "vIBSUF": "0.00"},
        vIBS="0.00",
        gCBS={"pCBS": "0.9000", "gDif": {"pDif": "100.00", "vDif": "6.70"}, "vCBS": "0.00"},
    )
    assert auditar(nfe(item(ibscbs=dif))).achados == []


def test_base_do_ibscbs_fora_da_conta_e_aviso():
    r = auditar(nfe(item(ibscbs=grupo(vBC="1000.00", gIBSUF={"pIBSUF": "0.1000", "vIBSUF": "1.00"}, vIBS="1.00",
                                       gCBS={"pCBS": "0.9000", "vCBS": "9.00"}))))
    assert r.ok  # a regra UB16-10 ainda não tem data: só aviso
    assert achados(r, "aviso") == {("vBC (IBS/CBS)", 1): (D("1000.00"), D("744.15"))}


def test_total_do_ibscbs_diferente_da_soma_dos_itens():
    total = "<IBSCBSTot><vBCIBSCBS>744.15</vBCIBSCBS><gIBS><vIBS>0.74</vIBS></gIBS><gCBS><vCBS>99.00</vCBS></gCBS></IBSCBSTot>"
    r = auditar(nfe(item(ibscbs=grupo()), total_extra=total))
    assert achados(r, "conta") == {("vCBS (total)", None): (D("99.00"), D("6.70"))}


def test_total_do_imposto_seletivo():
    r = auditar(nfe(item(ibscbs=grupo()), total_extra="<ISTot><vIS>5.00</vIS></ISTot>"))
    assert achados(r, "conta") == {("vIS (total)", None): (D("5.00"), D("0.00"))}


def test_vitem_em_2026_nao_soma_ibs_e_cbs():
    # 1000 (vProd) + 0 de tributos por fora: o IBS/CBS não entra em 2026 (VB01-10, exceção 1)
    assert auditar(nfe(item(ibscbs=grupo(), v_item="1000.00"))).achados == []
    r = auditar(nfe(item(ibscbs=grupo(), v_item="1007.44")))
    assert achados(r, "conta") == {("vItem", 1): (D("1007.44"), D("1000.00"))}


def test_vitem_e_vnftot_em_2027_somam_ibs_e_cbs():
    xml = nfe(
        item(ibscbs=grupo(), v_item="1007.44", pis={"PISAliq": {"CST": "01", "vBC": "0", "pPIS": "0", "vPIS": "0"}}),
        data="2027-03-15T10:00:00-03:00",
        total_extra="<vNFTot>1007.44</vNFTot>",
    )
    r = auditar(xml)
    assert ("vItem", 1) not in achados(r, "conta") and ("vNFTot", None) not in achados(r, "conta")
    errado = nfe(item(ibscbs=grupo(), v_item="1007.44"), data="2027-03-15T10:00:00-03:00", total_extra="<vNFTot>1000.00</vNFTot>")
    assert achados(auditar(errado), "conta")[("vNFTot", None)] == (D("1000.00"), D("1007.44"))


def test_cclass_trib_fora_do_anexo_da_lc_214_e_aviso():
    r = auditar(nfe(item(ncm="10063011", ibscbs=grupo())))  # arroz: Anexo I
    assert achados(r, "aviso")[("cClassTrib", 1)][0] == "000001"


# ---------- pasta de XMLs ----------


def _pasta(tmp_path):
    (tmp_path / "certa.xml").write_text(nfe(), encoding="utf-8")
    (tmp_path / "errada.xml").write_text(
        nfe(item(ibscbs=grupo(gCBS={"pCBS": "0.9000", "vCBS": "9.99"}))), encoding="utf-8"
    )
    (tmp_path / "quebrada.xml").write_text("<nfeProc><NFe>", encoding="utf-8")
    (tmp_path / "leia-me.txt").write_text("não é xml", encoding="utf-8")
    sub = tmp_path / "janeiro"
    sub.mkdir()
    (sub / "outra.xml").write_text(nfe(), encoding="utf-8")
    return tmp_path


def test_lote_conta_as_notas_e_agrupa_os_campos(tmp_path):
    lote = auditar_pasta(_pasta(tmp_path))
    assert (lote["total"], lote["ok"], lote["divergentes"], lote["erros"]) == (4, 2, 1, 1)
    assert lote["percentual_ok"] == 50.0
    assert {"tipo": "conta", "campo": "vCBS", "quantidade": 1} in lote["campos_mais_frequentes"]
    por_arquivo = {n["arquivo"]: n["situacao"] for n in lote["notas"]}
    assert por_arquivo["errada.xml"] == "divergente" and por_arquivo["quebrada.xml"] == "erro"
    assert por_arquivo[str(__import__("pathlib").Path("janeiro") / "outra.xml")] == "ok"


def test_resumo_em_texto_mostra_so_o_que_falhou(tmp_path):
    texto = resumo_texto(auditar_pasta(_pasta(tmp_path)))
    assert "Bateram: 50.0%" in texto and "errada.xml" in texto and "quebrada.xml" in texto
    assert "certa.xml" not in texto


def test_pasta_vazia(tmp_path):
    assert auditar_pasta(tmp_path)["percentual_ok"] is None


def test_linha_de_comando_audita_pasta(tmp_path, capsys):
    pasta = _pasta(tmp_path / "xmls") if (tmp_path / "xmls").mkdir() is None else None
    relatorio = tmp_path / "relatorio.json"
    assert main([str(pasta), "--json", str(relatorio)]) == 3  # há divergência e erro
    assert "Bateram: 50.0%" in capsys.readouterr().out
    assert '"percentual_ok": 50.0' in relatorio.read_text(encoding="utf-8")


def test_simples_nao_leva_o_aviso_da_base_do_regime_normal():
    sem_base = grupo(vBC="0.00", gIBSUF={"pIBSUF": "0.1000", "vIBSUF": "0.00"}, vIBS="0.00", gCBS={"pCBS": "0.9000", "vCBS": "0.00"})
    simples = nfe(item(ibscbs=sem_base), crt=1)
    assert [a for a in auditar(simples).achados if a.campo == "vBC (IBS/CBS)"] == []
    normal = nfe(item(ibscbs=sem_base), crt=3)
    assert [a for a in auditar(normal).achados if a.campo == "vBC (IBS/CBS)"]
