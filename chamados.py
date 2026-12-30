"""Central de chamados da SOS - Smart OverDrive Solutions.

Trabalho com suporte desde 1990 e aprendi uma coisa: chamado sem prazo
combinado vira discussão. Cliente acha que era urgente, suporte acha que
estava na fila, e ninguém tem registro.

Esta central registra cliente, problema e prioridade, calcula o prazo de
atendimento de cada prioridade, controla a mudança de status sem pular
etapa, guarda histórico de tudo e avisa o que está vencendo ou vencido.

Uso local, só biblioteca padrão. Dado de cliente real nunca vai para o
GitHub; o exemplo é fictício.
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

PRAZO_HORAS = {"critica": 4, "alta": 8, "media": 24, "baixa": 72}
TRANSICOES = {
    "aberto": {"em_atendimento", "cancelado"},
    "em_atendimento": {"aguardando_cliente", "resolvido", "cancelado"},
    "aguardando_cliente": {"em_atendimento", "cancelado"},
    "resolvido": {"fechado", "em_atendimento"},
    "fechado": set(),
    "cancelado": set(),
}


def criar_banco(caminho: Path) -> sqlite3.Connection:
    banco = sqlite3.connect(caminho)
    banco.row_factory = sqlite3.Row
    banco.executescript(
        """
        CREATE TABLE IF NOT EXISTS cliente (
            id INTEGER PRIMARY KEY,
            nome TEXT NOT NULL UNIQUE,
            contato TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS chamado (
            id INTEGER PRIMARY KEY,
            cliente_id INTEGER NOT NULL REFERENCES cliente (id),
            titulo TEXT NOT NULL,
            descricao TEXT NOT NULL DEFAULT '',
            prioridade TEXT NOT NULL CHECK (prioridade IN ('critica', 'alta', 'media', 'baixa')),
            status TEXT NOT NULL DEFAULT 'aberto',
            aberto_em TEXT NOT NULL,
            prazo_em TEXT NOT NULL,
            resolvido_em TEXT
        );
        CREATE TABLE IF NOT EXISTS historico (
            id INTEGER PRIMARY KEY,
            chamado_id INTEGER NOT NULL REFERENCES chamado (id),
            registrado_em TEXT NOT NULL,
            evento TEXT NOT NULL
        );
        """
    )
    return banco


def abrir_chamado(
    banco: sqlite3.Connection,
    cliente: str,
    titulo: str,
    prioridade: str,
    descricao: str = "",
    agora: datetime | None = None,
) -> int:
    if prioridade not in PRAZO_HORAS:
        raise ValueError(f"Prioridade inválida: {prioridade}")
    agora = agora or datetime.now()
    banco.execute("INSERT OR IGNORE INTO cliente (nome) VALUES (?)", (cliente,))
    cliente_id = banco.execute(
        "SELECT id FROM cliente WHERE nome = ?", (cliente,)
    ).fetchone()[0]
    prazo = agora + timedelta(hours=PRAZO_HORAS[prioridade])
    cursor = banco.execute(
        "INSERT INTO chamado "
        "(cliente_id, titulo, descricao, prioridade, aberto_em, prazo_em) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            cliente_id,
            titulo,
            descricao,
            prioridade,
            agora.isoformat(timespec="seconds"),
            prazo.isoformat(timespec="seconds"),
        ),
    )
    chamado_id = cursor.lastrowid
    banco.execute(
        "INSERT INTO historico (chamado_id, registrado_em, evento) VALUES (?, ?, ?)",
        (
            chamado_id,
            agora.isoformat(timespec="seconds"),
            f"Chamado aberto com prioridade {prioridade}, prazo até {prazo:%d/%m %H:%M}.",
        ),
    )
    banco.commit()
    return chamado_id


def mudar_status(
    banco: sqlite3.Connection,
    chamado_id: int,
    novo_status: str,
    agora: datetime | None = None,
) -> None:
    agora = agora or datetime.now()
    chamado = banco.execute(
        "SELECT * FROM chamado WHERE id = ?", (chamado_id,)
    ).fetchone()
    if chamado is None:
        raise ValueError(f"Chamado {chamado_id} não existe.")
    atual = chamado["status"]
    if novo_status not in TRANSICOES[atual]:
        raise ValueError(f"Não dá para ir de {atual} para {novo_status}.")
    resolvido_em = (
        agora.isoformat(timespec="seconds") if novo_status == "resolvido" else None
    )
    banco.execute(
        "UPDATE chamado SET status = ?, resolvido_em = COALESCE(?, resolvido_em) "
        "WHERE id = ?",
        (novo_status, resolvido_em, chamado_id),
    )
    banco.execute(
        "INSERT INTO historico (chamado_id, registrado_em, evento) VALUES (?, ?, ?)",
        (
            chamado_id,
            agora.isoformat(timespec="seconds"),
            f"Status mudou de {atual} para {novo_status}.",
        ),
    )
    banco.commit()


def alertas(
    banco: sqlite3.Connection, agora: datetime | None = None
) -> list[str]:
    agora = agora or datetime.now()
    linhas = []
    for chamado in banco.execute(
        "SELECT ch.*, cl.nome AS cliente FROM chamado ch "
        "JOIN cliente cl ON cl.id = ch.cliente_id "
        "WHERE ch.status NOT IN ('resolvido', 'fechado', 'cancelado') "
        "ORDER BY ch.prazo_em"
    ):
        prazo = datetime.fromisoformat(chamado["prazo_em"])
        if prazo < agora:
            linhas.append(
                f"VENCIDO #{chamado['id']} {chamado['cliente']}: "
                f"{chamado['titulo']} (prazo era {prazo:%d/%m %H:%M})"
            )
        elif prazo - agora <= timedelta(hours=4):
            linhas.append(
                f"VENCENDO #{chamado['id']} {chamado['cliente']}: "
                f"{chamado['titulo']} (prazo {prazo:%d/%m %H:%M})"
            )
    return linhas


def relatorio(banco: sqlite3.Connection) -> list[str]:
    linhas = []
    for linha in banco.execute(
        "SELECT status, COUNT(*) AS total FROM chamado GROUP BY status ORDER BY status"
    ):
        linhas.append(f"{linha['status']}: {linha['total']}")
    resolvidos = banco.execute(
        "SELECT COUNT(*) FROM chamado WHERE resolvido_em IS NOT NULL "
        "AND resolvido_em <= prazo_em"
    ).fetchone()[0]
    total_resolvidos = banco.execute(
        "SELECT COUNT(*) FROM chamado WHERE resolvido_em IS NOT NULL"
    ).fetchone()[0]
    if total_resolvidos:
        linhas.append(
            f"Resolvidos dentro do prazo: {resolvidos} de {total_resolvidos}"
        )
    return linhas


def exemplo(banco: sqlite3.Connection) -> None:
    agora = datetime.now()
    primeiro = abrir_chamado(
        banco,
        "Clínica Exemplo",
        "Sistema de agendamento fora do ar",
        "critica",
        agora=agora - timedelta(hours=6),
    )
    segundo = abrir_chamado(
        banco,
        "Papelaria Exemplo",
        "Impressora não imprime etiqueta",
        "media",
        agora=agora - timedelta(hours=2),
    )
    terceiro = abrir_chamado(
        banco,
        "Oficina Exemplo",
        "Trocar senha de acesso do balcão",
        "baixa",
        agora=agora - timedelta(days=1),
    )
    mudar_status(banco, segundo, "em_atendimento", agora=agora - timedelta(hours=1))
    mudar_status(banco, terceiro, "em_atendimento", agora=agora - timedelta(hours=20))
    mudar_status(banco, terceiro, "resolvido", agora=agora - timedelta(hours=18))
    print(f"Chamados fictícios criados: #{primeiro}, #{segundo}, #{terceiro}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banco", type=Path, default=Path("chamados.db"))
    sub = parser.add_subparsers(dest="comando", required=True)

    abrir = sub.add_parser("abrir", help="Abre chamado com prazo pela prioridade")
    abrir.add_argument("--cliente", required=True)
    abrir.add_argument("--titulo", required=True)
    abrir.add_argument("--prioridade", choices=sorted(PRAZO_HORAS), required=True)
    abrir.add_argument("--descricao", default="")

    status = sub.add_parser("status", help="Muda status respeitando o fluxo")
    status.add_argument("chamado_id", type=int)
    status.add_argument("novo_status", choices=sorted(TRANSICOES))

    sub.add_parser("alertas", help="Mostra chamado vencido ou vencendo")
    sub.add_parser("relatorio", help="Resumo por status e prazo cumprido")
    sub.add_parser("exemplo", help="Cria chamados fictícios para conhecer a ferramenta")

    argumentos = parser.parse_args()
    banco = criar_banco(argumentos.banco)

    if argumentos.comando == "abrir":
        chamado_id = abrir_chamado(
            banco,
            argumentos.cliente,
            argumentos.titulo,
            argumentos.prioridade,
            argumentos.descricao,
        )
        print(f"Chamado #{chamado_id} aberto.")
    elif argumentos.comando == "status":
        mudar_status(banco, argumentos.chamado_id, argumentos.novo_status)
        print("Status atualizado e registrado no histórico.")
    elif argumentos.comando == "alertas":
        print("\n".join(alertas(banco)) or "Nenhum chamado vencendo.")
    elif argumentos.comando == "relatorio":
        print("\n".join(relatorio(banco)) or "Nenhum chamado ainda.")
    else:
        exemplo(banco)
        print("\n".join(alertas(banco)))
        print("\n".join(relatorio(banco)))


if __name__ == "__main__":
    main()
