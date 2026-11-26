"""Camada de acesso a dados (SQLite) do inventário."""
from __future__ import annotations

import csv
import sqlite3
from collections.abc import Iterable
from datetime import datetime
from pathlib import Path

from .models import TRANSICOES, Ativo, Categoria, Movimentacao, Status

SCHEMA = """
CREATE TABLE IF NOT EXISTS ativos (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    serial       TEXT    NOT NULL UNIQUE,
    categoria    TEXT    NOT NULL,
    marca        TEXT    NOT NULL,
    modelo       TEXT    NOT NULL,
    status       TEXT    NOT NULL DEFAULT 'disponivel',
    local        TEXT    NOT NULL DEFAULT 'Estoque',
    responsavel  TEXT,
    observacao   TEXT,
    criado_em    TEXT    NOT NULL,
    atualizado_em TEXT   NOT NULL
);

CREATE TABLE IF NOT EXISTS movimentacoes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    ativo_id        INTEGER NOT NULL REFERENCES ativos(id) ON DELETE CASCADE,
    status_anterior TEXT    NOT NULL,
    status_novo     TEXT    NOT NULL,
    local           TEXT    NOT NULL,
    responsavel     TEXT,
    motivo          TEXT,
    data_hora       TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ativos_status    ON ativos(status);
CREATE INDEX IF NOT EXISTS idx_ativos_categoria ON ativos(categoria);
"""

CAMPOS_CSV = ["serial", "categoria", "marca", "modelo", "status", "local", "responsavel", "observacao"]


class ErroInventario(Exception):
    """Erro de regra de negócio do inventário."""


def _agora() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Inventario:
    """Repositório de ativos de TI com histórico de movimentações."""

    def __init__(self, caminho: str | Path = "inventario.db") -> None:
        self.conexao = sqlite3.connect(str(caminho))
        self.conexao.row_factory = sqlite3.Row
        self.conexao.execute("PRAGMA foreign_keys = ON")
        self.conexao.executescript(SCHEMA)

    # ---------- utilitários ----------
    def fechar(self) -> None:
        self.conexao.close()

    def __enter__(self) -> Inventario:
        return self

    def __exit__(self, *_exc) -> None:
        self.fechar()

    @staticmethod
    def _para_ativo(linha: sqlite3.Row) -> Ativo:
        return Ativo(
            id=linha["id"],
            serial=linha["serial"],
            categoria=Categoria(linha["categoria"]),
            marca=linha["marca"],
            modelo=linha["modelo"],
            status=Status(linha["status"]),
            local=linha["local"],
            responsavel=linha["responsavel"],
            observacao=linha["observacao"],
        )

    # ---------- CRUD ----------
    def cadastrar(self, ativo: Ativo) -> Ativo:
        serial = ativo.serial.strip().upper()
        if not serial:
            raise ErroInventario("O serial é obrigatório.")
        agora = _agora()
        try:
            with self.conexao:
                self.conexao.execute(
                    """INSERT INTO ativos (serial, categoria, marca, modelo, status, local,
                                           responsavel, observacao, criado_em, atualizado_em)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (serial, ativo.categoria.value, ativo.marca.strip(), ativo.modelo.strip(),
                     ativo.status.value, ativo.local.strip(), ativo.responsavel,
                     ativo.observacao, agora, agora),
                )
        except sqlite3.IntegrityError as exc:
            raise ErroInventario(f"Já existe um ativo com o serial {serial}.") from exc
        return self.buscar(serial)  # type: ignore[return-value]

    def buscar(self, serial: str) -> Ativo | None:
        linha = self.conexao.execute(
            "SELECT * FROM ativos WHERE serial = ?", (serial.strip().upper(),)
        ).fetchone()
        return self._para_ativo(linha) if linha else None

    def listar(
        self,
        status: Status | None = None,
        categoria: Categoria | None = None,
        busca: str | None = None,
    ) -> list[Ativo]:
        sql = "SELECT * FROM ativos WHERE 1=1"
        parametros: list[str] = []
        if status:
            sql += " AND status = ?"
            parametros.append(status.value)
        if categoria:
            sql += " AND categoria = ?"
            parametros.append(categoria.value)
        if busca:
            sql += " AND (serial LIKE ? OR marca LIKE ? OR modelo LIKE ? OR local LIKE ?)"
            parametros.extend([f"%{busca}%"] * 4)
        sql += " ORDER BY categoria, marca, modelo, serial"
        return [self._para_ativo(r) for r in self.conexao.execute(sql, parametros)]

    def remover(self, serial: str) -> None:
        with self.conexao:
            cursor = self.conexao.execute("DELETE FROM ativos WHERE serial = ?", (serial.strip().upper(),))
        if cursor.rowcount == 0:
            raise ErroInventario(f"Ativo {serial} não encontrado.")

    # ---------- regras de negócio ----------
    def movimentar(
        self,
        serial: str,
        novo_status: Status,
        local: str | None = None,
        responsavel: str | None = None,
        motivo: str | None = None,
    ) -> Ativo:
        ativo = self.buscar(serial)
        if ativo is None:
            raise ErroInventario(f"Ativo {serial} não encontrado.")
        if novo_status != ativo.status and novo_status not in TRANSICOES[ativo.status]:
            raise ErroInventario(
                f"Transição inválida: {ativo.status.value} → {novo_status.value}."
            )
        if novo_status == Status.EM_USO and not (responsavel or ativo.responsavel):
            raise ErroInventario("Para colocar em uso, informe o responsável.")

        destino = (local or ativo.local).strip()
        # Só ativos "em uso" têm responsável; ao devolver/consertar, o vínculo é limpo.
        dono = (responsavel or ativo.responsavel) if novo_status == Status.EM_USO else None
        agora = _agora()
        with self.conexao:
            self.conexao.execute(
                """UPDATE ativos SET status = ?, local = ?, responsavel = ?, atualizado_em = ?
                   WHERE id = ?""",
                (novo_status.value, destino, dono, agora, ativo.id),
            )
            self.conexao.execute(
                """INSERT INTO movimentacoes (ativo_id, status_anterior, status_novo, local,
                                              responsavel, motivo, data_hora)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (ativo.id, ativo.status.value, novo_status.value, destino, dono, motivo, agora),
            )
        return self.buscar(serial)  # type: ignore[return-value]

    def historico(self, serial: str) -> list[Movimentacao]:
        linhas = self.conexao.execute(
            """SELECT a.serial, m.* FROM movimentacoes m
               JOIN ativos a ON a.id = m.ativo_id
               WHERE a.serial = ? ORDER BY m.id""",
            (serial.strip().upper(),),
        ).fetchall()
        return [
            Movimentacao(
                serial=r["serial"],
                status_anterior=Status(r["status_anterior"]),
                status_novo=Status(r["status_novo"]),
                local=r["local"],
                responsavel=r["responsavel"],
                motivo=r["motivo"],
                data_hora=r["data_hora"],
            )
            for r in linhas
        ]

    # ---------- relatórios ----------
    def resumo(self) -> dict[str, dict[str, int]]:
        """Quantidade por categoria x status (base do relatório gerencial)."""
        tabela: dict[str, dict[str, int]] = {}
        for linha in self.conexao.execute(
            "SELECT categoria, status, COUNT(*) AS qtd FROM ativos GROUP BY categoria, status"
        ):
            tabela.setdefault(linha["categoria"], {})[linha["status"]] = linha["qtd"]
        return tabela

    # ---------- CSV ----------
    def importar_csv(self, caminho: str | Path) -> tuple[int, list[str]]:
        inseridos, erros = 0, []
        with open(caminho, newline="", encoding="utf-8-sig") as arquivo:
            for numero, linha in enumerate(csv.DictReader(arquivo), start=2):
                try:
                    self.cadastrar(
                        Ativo(
                            serial=linha["serial"],
                            categoria=Categoria.from_text(linha["categoria"]),
                            marca=linha["marca"],
                            modelo=linha["modelo"],
                            status=Status.from_text(linha.get("status") or "disponivel"),
                            local=linha.get("local") or "Estoque",
                            responsavel=linha.get("responsavel") or None,
                            observacao=linha.get("observacao") or None,
                        )
                    )
                    inseridos += 1
                except (ErroInventario, ValueError, KeyError) as exc:
                    erros.append(f"linha {numero}: {exc}")
        return inseridos, erros

    def exportar_csv(self, caminho: str | Path, ativos: Iterable[Ativo] | None = None) -> int:
        registros = list(ativos) if ativos is not None else self.listar()
        with open(caminho, "w", newline="", encoding="utf-8-sig") as arquivo:
            escritor = csv.DictWriter(arquivo, fieldnames=CAMPOS_CSV)
            escritor.writeheader()
            for a in registros:
                escritor.writerow({
                    "serial": a.serial, "categoria": a.categoria.value, "marca": a.marca,
                    "modelo": a.modelo, "status": a.status.value, "local": a.local,
                    "responsavel": a.responsavel or "", "observacao": a.observacao or "",
                })
        return len(registros)
