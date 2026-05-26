"""
test_llm_client.py — Testes do cliente LLM com mock.
Testa retry, backoff e tratamento de erros sem chamar o Ollama.
Execução: python3 -m pytest tests/test_llm_client.py -v
"""
import sys
import os
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))


class TestLLMClient(unittest.TestCase):

    @patch("llm_client.requests.post")
    def test_chamada_bem_sucedida(self, mock_post):
        """Deve retornar conteúdo da resposta quando OK."""
        from llm_client import call_llm
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "message": {"content": "Resumo gerado com sucesso."}
        }
        mock_resp.raise_for_status.return_value = None
        mock_post.return_value = mock_resp

        resultado = call_llm("system prompt", "texto do chunk")
        assert resultado == "Resumo gerado com sucesso."
        assert mock_post.call_count == 1

    @patch("llm_client.time.sleep")
    @patch("llm_client.requests.post")
    def test_retry_em_falha(self, mock_post, mock_sleep):
        """Deve tentar 3 vezes antes de falhar definitivamente."""
        from llm_client import call_llm
        mock_post.side_effect = Exception("Connection refused")

        with self.assertRaises(Exception):
            call_llm("system", "texto", max_retries=3)

        assert mock_post.call_count == 3

    @patch("llm_client.time.sleep")
    @patch("llm_client.requests.post")
    def test_backoff_exponencial(self, mock_post, mock_sleep):
        """Deve usar backoff exponencial: 1s, 2s entre tentativas."""
        from llm_client import call_llm
        mock_post.side_effect = Exception("timeout")

        with self.assertRaises(Exception):
            call_llm("system", "texto", max_retries=3)

        # Verificar chamadas ao sleep: 2^0=1, 2^1=2
        sleep_calls = [c[0][0] for c in mock_sleep.call_args_list]
        assert sleep_calls == [1, 2], f"Backoff incorreto: {sleep_calls}"

    @patch("llm_client.time.sleep")
    @patch("llm_client.requests.post")
    def test_sucesso_na_segunda_tentativa(self, mock_post, mock_sleep):
        """Deve ter sucesso se a segunda tentativa funcionar."""
        from llm_client import call_llm
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "message": {"content": "Entidades extraídas."}
        }
        mock_resp.raise_for_status.return_value = None

        mock_post.side_effect = [Exception("timeout"), mock_resp]

        resultado = call_llm("system", "texto", max_retries=3)
        assert resultado == "Entidades extraídas."
        assert mock_post.call_count == 2

    @patch("llm_client.requests.post")
    def test_trunca_texto_longo(self, mock_post):
        """Texto maior que 2000 chars deve ser truncado."""
        from llm_client import call_llm
        mock_resp = MagicMock()
        mock_resp.json.return_value = {
            "message": {"content": "ok"}
        }
        mock_resp.raise_for_status.return_value = None
        mock_post.return_value = mock_resp

        texto_longo = "x" * 5000
        call_llm("system", texto_longo)

        chamada = mock_post.call_args[1]["json"]
        user_content = chamada["messages"][1]["content"]
        assert len(user_content) <= 2000


if __name__ == "__main__":
    unittest.main(verbosity=2)
