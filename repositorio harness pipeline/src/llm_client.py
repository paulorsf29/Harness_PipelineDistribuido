import requests
import time

MODEL = "llama3.2:1b"
OLLAMA_URL = "http://localhost:11434/api/chat"


def call_llm(system_prompt: str, user_text: str, max_retries: int = 3) -> str:
    """
    Chama o modelo via Ollama com retry e backoff exponencial.
    Requisito: tolerância a falhas com retry 2^n segundos.
    """
    for attempt in range(max_retries):
        try:
            resp = requests.post(OLLAMA_URL, json={
                "model": MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user",   "content": user_text[:2000]}
                ],
                "stream": False
            }, timeout=120)
            resp.raise_for_status()
            return resp.json()["message"]["content"]
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            wait = 2 ** attempt
            print(f"[LLM] Tentativa {attempt+1} falhou: {e}. Aguardando {wait}s...")
            time.sleep(wait)
