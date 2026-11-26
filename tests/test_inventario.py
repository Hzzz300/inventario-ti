import pytest

from inventario.cli import main
from inventario.models import Ativo, Categoria, Status
from inventario.repositorio import ErroInventario, Inventario


@pytest.fixture
def inv(tmp_path):
    with Inventario(tmp_path / "teste.db") as banco:
        yield banco


def _notebook(serial="nb-001"):
    return Ativo(serial=serial, categoria=Categoria.NOTEBOOK, marca="Dell", modelo="Latitude 5440")


def test_cadastrar_normaliza_serial(inv):
    a = inv.cadastrar(_notebook())
    assert a.serial == "NB-001"
    assert a.status is Status.DISPONIVEL


def test_serial_duplicado_e_bloqueado(inv):
    inv.cadastrar(_notebook())
    with pytest.raises(ErroInventario, match="Já existe"):
        inv.cadastrar(_notebook("NB-001"))


def test_colocar_em_uso_exige_responsavel(inv):
    inv.cadastrar(_notebook())
    with pytest.raises(ErroInventario, match="responsável"):
        inv.movimentar("NB-001", Status.EM_USO)


def test_movimentacao_gera_historico_e_limpa_responsavel(inv):
    inv.cadastrar(_notebook())
    inv.movimentar("NB-001", Status.EM_USO, local="Loja Centro", responsavel="Ana")
    a = inv.movimentar("NB-001", Status.MANUTENCAO, local="Laboratório", motivo="Tela piscando")
    assert a.status is Status.MANUTENCAO and a.responsavel is None
    hist = inv.historico("NB-001")
    assert [m.status_novo for m in hist] == [Status.EM_USO, Status.MANUTENCAO]
    assert hist[1].motivo == "Tela piscando"


def test_condenado_nao_volta_a_operar(inv):
    inv.cadastrar(_notebook())
    inv.movimentar("NB-001", Status.CONDENADO, motivo="Placa-mãe queimada")
    with pytest.raises(ErroInventario, match="Transição inválida"):
        inv.movimentar("NB-001", Status.DISPONIVEL)


def test_filtros_e_resumo(inv):
    inv.cadastrar(_notebook("NB-001"))
    inv.cadastrar(Ativo(serial="MQ-01", categoria=Categoria.MAQUININHA, marca="Verifone", modelo="VX820"))
    inv.movimentar("MQ-01", Status.DANIFICADO)
    assert [a.serial for a in inv.listar(status=Status.DANIFICADO)] == ["MQ-01"]
    assert [a.serial for a in inv.listar(busca="Latitude")] == ["NB-001"]
    assert inv.resumo() == {"maquininha": {"danificado": 1}, "notebook": {"disponivel": 1}}


def test_csv_ida_e_volta(inv, tmp_path):
    inv.cadastrar(_notebook())
    arquivo = tmp_path / "ativos.csv"
    assert inv.exportar_csv(arquivo) == 1
    with Inventario(tmp_path / "outro.db") as novo:
        ok, erros = novo.importar_csv(arquivo)
        assert (ok, erros) == (1, [])
        assert novo.buscar("NB-001").modelo == "Latitude 5440"


def test_importar_reporta_linhas_invalidas(inv, tmp_path):
    arquivo = tmp_path / "ruim.csv"
    arquivo.write_text("serial,categoria,marca,modelo\nX1,geladeira,Brastemp,Frost\n", encoding="utf-8")
    ok, erros = inv.importar_csv(arquivo)
    assert ok == 0 and "Categoria inválida" in erros[0]


def test_cli_fluxo_completo(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert main(["--db", db, "cadastrar", "IMP-7", "impressora_fiscal", "Bematech", "MP-4200 TH"]) == 0
    assert main(["--db", db, "movimentar", "IMP-7", "em_uso", "--responsavel", "Caixa 2"]) == 0
    assert main(["--db", db, "listar"]) == 0
    saida = capsys.readouterr().out
    assert "IMP-7" in saida and "Caixa 2" in saida
    with pytest.raises(SystemExit):  # status inexistente é rejeitado pelo argparse
        main(["--db", db, "movimentar", "IMP-7", "voando"])


def test_cli_erro_retorna_codigo_1(tmp_path, capsys):
    db = str(tmp_path / "cli.db")
    assert main(["--db", db, "historico", "NAO-EXISTE"]) == 0
    assert main(["--db", db, "remover", "NAO-EXISTE"]) == 1
    assert "não encontrado" in capsys.readouterr().err
