"""Interface de linha de comando do inventário de TI.

Exemplos:
    inventario cadastrar NB-001 notebook Dell "Latitude 5440"
    inventario listar --status disponivel
    inventario movimentar NB-001 em_uso --responsavel "Ana" --local "Loja Centro"
    inventario historico NB-001
    inventario resumo
"""
from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .models import Ativo, Categoria, Status
from .repositorio import ErroInventario, Inventario

ICONES = {
    Status.DISPONIVEL: "🟢", Status.EM_USO: "🔵", Status.MANUTENCAO: "🟡",
    Status.DANIFICADO: "🟠", Status.CONDENADO: "🔴",
}


def _tabela(cabecalho: list[str], linhas: list[list[str]]) -> str:
    colunas = zip(cabecalho, *linhas, strict=True)
    larguras = [max(len(str(c)) for c in coluna) for coluna in colunas]

    def fmt(linha: list[str]) -> str:
        return "  ".join(str(c).ljust(w) for c, w in zip(linha, larguras, strict=True))

    separador = "  ".join("─" * w for w in larguras)
    return "\n".join([fmt(cabecalho), separador, *(fmt(linha) for linha in linhas)])


def _criar_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="inventario", description="📦 Inventário de ativos de TI")
    p.add_argument("--db", default=os.environ.get("INVENTARIO_DB", "inventario.db"),
                   help="arquivo do banco SQLite (padrão: inventario.db ou $INVENTARIO_DB)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="comando", required=True)

    c = sub.add_parser("cadastrar", help="cadastra um novo ativo")
    c.add_argument("serial"); c.add_argument("categoria", type=Categoria.from_text)
    c.add_argument("marca"); c.add_argument("modelo")
    c.add_argument("--local", default="Estoque"); c.add_argument("--obs")

    ls = sub.add_parser("listar", help="lista ativos com filtros")
    ls.add_argument("--status", type=Status.from_text)
    ls.add_argument("--categoria", type=Categoria.from_text)
    ls.add_argument("--busca", help="texto em serial, marca, modelo ou local")

    m = sub.add_parser("movimentar", help="altera status/local de um ativo e registra no histórico")
    m.add_argument("serial"); m.add_argument("status", type=Status.from_text)
    m.add_argument("--local"); m.add_argument("--responsavel"); m.add_argument("--motivo")

    h = sub.add_parser("historico", help="mostra o histórico de movimentações de um ativo")
    h.add_argument("serial")

    sub.add_parser("resumo", help="quadro gerencial: categoria x status")

    i = sub.add_parser("importar", help="importa ativos de um CSV")
    i.add_argument("arquivo")

    e = sub.add_parser("exportar", help="exporta ativos para CSV")
    e.add_argument("arquivo"); e.add_argument("--status", type=Status.from_text)

    r = sub.add_parser("remover", help="remove um ativo (e seu histórico)")
    r.add_argument("serial")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _criar_parser().parse_args(argv)
    try:
        with Inventario(args.db) as inv:
            if args.comando == "cadastrar":
                a = inv.cadastrar(Ativo(serial=args.serial, categoria=args.categoria, marca=args.marca,
                                        modelo=args.modelo, local=args.local, observacao=args.obs))
                print(f"✅ Cadastrado: {a.serial} ({a.categoria.value} {a.marca} {a.modelo})")

            elif args.comando == "listar":
                ativos = inv.listar(args.status, args.categoria, args.busca)
                linhas = [[f"{ICONES[a.status]} {a.status.value}", a.serial, a.categoria.value,
                           f"{a.marca} {a.modelo}", a.local, a.responsavel or "-"] for a in ativos]
                print(_tabela(["STATUS", "SERIAL", "CATEGORIA", "EQUIPAMENTO", "LOCAL", "RESPONSÁVEL"], linhas))
                print(f"\n{len(ativos)} ativo(s).")

            elif args.comando == "movimentar":
                a = inv.movimentar(args.serial, args.status, args.local, args.responsavel, args.motivo)
                print(f"🔄 {a.serial}: agora {ICONES[a.status]} {a.status.value} em '{a.local}'")

            elif args.comando == "historico":
                movs = inv.historico(args.serial)
                if not movs:
                    print("Sem movimentações registradas."); return 0
                linhas = [[m.data_hora.replace("T", " "), f"{m.status_anterior.value} → {m.status_novo.value}",
                           m.local, m.responsavel or "-", m.motivo or "-"] for m in movs]
                print(_tabela(["DATA/HORA", "MUDANÇA", "LOCAL", "RESPONSÁVEL", "MOTIVO"], linhas))

            elif args.comando == "resumo":
                dados = inv.resumo()
                colunas = [s.value for s in Status]
                linhas = []
                for cat, cont in sorted(dados.items()):
                    linhas.append([cat, *[str(cont.get(c, 0)) for c in colunas], str(sum(cont.values()))])
                print(_tabela(["CATEGORIA", *colunas, "TOTAL"], linhas))

            elif args.comando == "importar":
                ok, erros = inv.importar_csv(args.arquivo)
                print(f"📥 {ok} ativo(s) importado(s).")
                for erro in erros:
                    print(f"   ⚠️  {erro}")

            elif args.comando == "exportar":
                n = inv.exportar_csv(args.arquivo, inv.listar(args.status) if args.status else None)
                print(f"📤 {n} ativo(s) exportado(s) para {args.arquivo}")

            elif args.comando == "remover":
                inv.remover(args.serial)
                print(f"🗑️  {args.serial.upper()} removido.")
    except ErroInventario as exc:
        print(f"❌ {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
