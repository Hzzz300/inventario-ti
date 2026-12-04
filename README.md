<div align="center">

# 📦 inventario-ti

**Controle de ativos de TI direto do terminal: cadastro, status, movimentações com histórico e relatórios.**

[![CI](https://github.com/Hzzz300/inventario-ti/actions/workflows/ci.yml/badge.svg)](https://github.com/Hzzz300/inventario-ti/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-6d28d9?logo=python&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-sem%20servidor-a855f7?logo=sqlite&logoColor=white)
![Dependências](https://img.shields.io/badge/depend%C3%AAncias-zero-ec4899)
![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-8b5cf6)
![Status](https://img.shields.io/badge/status-v1.0%20est%C3%A1vel-4ade80)

</div>

---

## 💡 Por que este projeto existe

No suporte de TI e no varejo, controlar **notebooks, impressoras fiscais e maquininhas** costuma ficar espalhado em planilhas: ninguém sabe ao certo **o que está disponível, com quem está, o que foi para manutenção e o que deve ser descartado**.

O **inventario-ti** resolve isso com um banco SQLite local e uma CLI simples, aplicando **regras de negócio reais**:

- 🔒 Um ativo **condenado não pode voltar a operar**.
- 👤 Para ficar **em uso**, é **obrigatório informar o responsável**.
- 🧾 **Toda mudança vira histórico** (quem, onde, quando e por quê), pronto para auditoria.

## ✨ Funcionalidades

| Recurso | Comando |
|---|---|
| Cadastrar ativo | `inventario cadastrar NB-001 notebook Dell "Latitude 5440"` |
| Listar com filtros | `inventario listar --status disponivel --categoria notebook` |
| Buscar | `inventario listar --busca "VX820"` |
| Movimentar (com histórico) | `inventario movimentar NB-001 em_uso --responsavel "Ana" --local "Loja Centro"` |
| Ver histórico | `inventario historico NB-001` |
| Quadro gerencial | `inventario resumo` |
| Importar / exportar CSV | `inventario importar ativos.csv` · `inventario exportar saida.csv` |

## 🚀 Começando

```bash
git clone https://github.com/Hzzz300/inventario-ti.git
cd inventario-ti
pip install -e .
inventario importar exemplos/ativos_exemplo.csv
inventario resumo
```

> Sem instalar: `PYTHONPATH=src python -m inventario resumo` (Windows: `$env:PYTHONPATH="src"; python -m inventario resumo`)

## 🖥️ Demonstração

```text
$ inventario resumo
CATEGORIA          disponivel  em_uso  manutencao  danificado  condenado  TOTAL
─────────────────  ──────────  ──────  ──────────  ──────────  ─────────  ─────
impressora_fiscal  1           1       0           1           0          3
maquininha         1           1       0           0           1          3
notebook           1           2       1           0           0          4

$ inventario listar --status disponivel
STATUS        SERIAL      CATEGORIA          EQUIPAMENTO           LOCAL    RESPONSÁVEL
────────────  ──────────  ─────────────────  ────────────────────  ───────  ───────────
🟢 disponivel  FIS-DT-001  impressora_fiscal  DATECS DP-25          Estoque  -
🟢 disponivel  MQ-IN-001   maquininha         Ingenico M430         Estoque  -
🟢 disponivel  NB-AP-001   notebook           Apple MacBook Air M1  Estoque  -
```

## 🔄 Ciclo de vida do ativo

```mermaid
stateDiagram-v2
    [*] --> disponivel
    disponivel --> em_uso: entregue (exige responsável)
    em_uso --> disponivel: devolvido
    disponivel --> manutencao
    em_uso --> manutencao: defeito
    manutencao --> disponivel: consertado
    disponivel --> danificado
    em_uso --> danificado
    manutencao --> danificado
    danificado --> manutencao: reparo
    disponivel --> condenado
    manutencao --> condenado
    danificado --> condenado: descarte
    condenado --> [*]
```

## 🗄️ Modelo de dados

```mermaid
erDiagram
    ATIVOS ||--o{ MOVIMENTACOES : possui
    ATIVOS {
        int id PK
        text serial UK
        text categoria
        text marca
        text modelo
        text status
        text local
        text responsavel
    }
    MOVIMENTACOES {
        int id PK
        int ativo_id FK
        text status_anterior
        text status_novo
        text local
        text responsavel
        text motivo
        text data_hora
    }
```

## 🧱 Estrutura

```
inventario-ti/
├── src/inventario/
│   ├── models.py        # domínio: Status, Categoria, regras de transição
│   ├── repositorio.py   # acesso a dados (SQLite) + regras de negócio
│   └── cli.py           # interface de linha de comando
├── tests/               # testes automatizados (pytest)
├── exemplos/            # CSV de exemplo para começar
└── .github/workflows/   # CI: lint (ruff) + testes em Python 3.10–3.13
```

## 🧪 Qualidade

```bash
pip install -e ".[dev]"
ruff check .     # padrão de código
pytest -q        # 10 testes: regras de negócio, CSV e CLI
```

## 📚 O que aprendi

- **Modelar regra de negócio no domínio**, não na interface: as transições de status ficam em `models.py` e valem para CLI, CSV e qualquer interface futura.
- **SQLite com histórico de auditoria**: cada movimentação vira uma linha imutável em `MOVIMENTACOES`.
- **Testar o que importa**: os testes cobrem as regras ("condenado não volta", "em uso exige responsável"), não só o caminho feliz.
- **CI em matriz** (Python 3.10 a 3.13) com lint e testes a cada push.

## 📌 Status

✅ **v1.0.0 estável** (nov/2026), com CI verde. Evolui pelos itens abaixo.

## 🗺️ Próximos passos
- [ ] Relatório HTML com gráficos
- [ ] API REST (FastAPI) para integrar com outros sistemas
- [ ] Interface web simples
- [ ] Alertas de garantia vencendo

## 📄 Licença
[MIT](LICENSE): use, estude e adapte à vontade.

---
<div align="center">Feito por <a href="https://github.com/Hzzz300">Patryck Hartz</a> 💜, a partir da rotina real de gestão de ativos no suporte de TI.</div>
