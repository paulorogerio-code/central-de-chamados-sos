import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from chamados import abrir_chamado, alertas, criar_banco, mudar_status, relatorio


class TestChamados(unittest.TestCase):
    def setUp(self):
        self.banco = criar_banco(Path(":memory:"))
        self.agora = datetime(2026, 12, 28, 12, 0)

    def test_prazo_pela_prioridade(self):
        chamado_id = abrir_chamado(
            self.banco, "Cliente", "Sistema fora do ar", "critica", agora=self.agora
        )
        prazo = self.banco.execute(
            "SELECT prazo_em FROM chamado WHERE id = ?", (chamado_id,)
        ).fetchone()[0]
        self.assertEqual(prazo, "2026-12-28T16:00:00")

    def test_nao_pula_etapa(self):
        chamado_id = abrir_chamado(
            self.banco, "Cliente", "Problema", "media", agora=self.agora
        )
        with self.assertRaises(ValueError):
            mudar_status(self.banco, chamado_id, "resolvido", agora=self.agora)

    def test_alerta_de_vencido_e_relatorio(self):
        abrir_chamado(
            self.banco,
            "Cliente",
            "Urgente",
            "critica",
            agora=self.agora - timedelta(hours=6),
        )
        outro = abrir_chamado(
            self.banco, "Cliente", "Simples", "baixa", agora=self.agora
        )
        mudar_status(self.banco, outro, "em_atendimento", agora=self.agora)
        mudar_status(self.banco, outro, "resolvido", agora=self.agora)
        self.assertIn("VENCIDO", "\n".join(alertas(self.banco, agora=self.agora)))
        self.assertIn(
            "Resolvidos dentro do prazo: 1 de 1",
            "\n".join(relatorio(self.banco)),
        )


if __name__ == "__main__":
    unittest.main()
