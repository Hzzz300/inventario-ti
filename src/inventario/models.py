"""Modelos de domínio do inventário de TI."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Status(str, Enum):
    """Ciclo de vida de um ativo de TI."""

    DISPONIVEL = "disponivel"
    EM_USO = "em_uso"
    MANUTENCAO = "manutencao"
    DANIFICADO = "danificado"
    CONDENADO = "condenado"

    @classmethod
    def from_text(cls, valor: str) -> Status:
        normalizado = valor.strip().lower().replace(" ", "_").replace("-", "_")
        for status in cls:
            if status.value == normalizado:
                return status
        validos = ", ".join(s.value for s in cls)
        raise ValueError(f"Status inválido: '{valor}'. Use um destes: {validos}")


class Categoria(str, Enum):
    """Tipos de equipamento mais comuns em operações de varejo e escritório."""

    NOTEBOOK = "notebook"
    DESKTOP = "desktop"
    MONITOR = "monitor"
    IMPRESSORA = "impressora"
    IMPRESSORA_FISCAL = "impressora_fiscal"
    MAQUININHA = "maquininha"
    CELULAR = "celular"
    REDE = "rede"
    OUTRO = "outro"

    @classmethod
    def from_text(cls, valor: str) -> Categoria:
        normalizado = valor.strip().lower().replace(" ", "_").replace("-", "_")
        for categoria in cls:
            if categoria.value == normalizado:
                return categoria
        validos = ", ".join(c.value for c in cls)
        raise ValueError(f"Categoria inválida: '{valor}'. Use uma destas: {validos}")


# Transições permitidas: impede, por exemplo, reativar um equipamento condenado.
TRANSICOES: dict[Status, set[Status]] = {
    Status.DISPONIVEL: {Status.EM_USO, Status.MANUTENCAO, Status.DANIFICADO, Status.CONDENADO},
    Status.EM_USO: {Status.DISPONIVEL, Status.MANUTENCAO, Status.DANIFICADO},
    Status.MANUTENCAO: {Status.DISPONIVEL, Status.DANIFICADO, Status.CONDENADO},
    Status.DANIFICADO: {Status.MANUTENCAO, Status.CONDENADO},
    Status.CONDENADO: set(),
}


@dataclass(frozen=True)
class Ativo:
    serial: str
    categoria: Categoria
    marca: str
    modelo: str
    status: Status = Status.DISPONIVEL
    local: str = "Estoque"
    responsavel: str | None = None
    observacao: str | None = None
    id: int | None = None


@dataclass(frozen=True)
class Movimentacao:
    serial: str
    status_anterior: Status
    status_novo: Status
    local: str
    responsavel: str | None
    motivo: str | None
    data_hora: str
