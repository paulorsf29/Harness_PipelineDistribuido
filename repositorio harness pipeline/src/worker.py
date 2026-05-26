"""
Worker — fase MAP do pipeline.
Consome mensagens da fila SQS e chama o modelo de linguagem
para cada chunk. Dois workers rodam em paralelo em instâncias
EC2 separadas, demonstrando paralelismo real entre processos.
"""
import boto3
import json
import time
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from llm_client import call_llm
import cloudwatch_metrics as cw

QUEUE_URL  = os.getenv("QUEUE_URL",
    "https://sqs.us-east-1.amazonaws.com/609331005234/chunks-queue")
TABLE_NAME = os.getenv("DYNAMO_TABLE", "chunks-results")
WORKER_ID  = os.getenv("WORKER_ID", "worker-1")
REGION     = "us-east-1"

sqs    = boto3.client("sqs", region_name=REGION)
dynamo = boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)


def load_prompt(name: str) -> str:
    base = os.path.dirname(os.path.dirname(__file__))
    with open(os.path.join(base, "prompts", name)) as f:
        return f.read().strip()


PROMPT_SUMMARY  = load_prompt("system_summarize.txt")
PROMPT_ENTITIES = load_prompt("system_entities.txt")
PROMPT_CLASSIFY = load_prompt("system_classify.txt")


def process_chunk(body: dict) -> None:
    """
    Processa um chunk: resumo + entidades + categoria.
    Mede latência e envia para CloudWatch.
    """
    text = body["text"]
    t0 = time.time()

    print(f"[{WORKER_ID}] Resumindo...")
    summary = call_llm(PROMPT_SUMMARY, text)

    print(f"[{WORKER_ID}] Extraindo entidades...")
    entities = call_llm(PROMPT_ENTITIES, text)

    print(f"[{WORKER_ID}] Classificando...")
    category = call_llm(PROMPT_CLASSIFY, text)

    latency = int((time.time() - t0) * 1000)

    try:
        entities_json = json.loads(entities)
    except Exception:
        entities_json = {"entidades": [], "raw": entities}

    item = {
        "doc_id":       body["doc_id"],
        "chunk_id":     body["chunk_id"],
        "chunk_idx":    str(body["chunk_idx"]),
        "total_chunks": str(body["total_chunks"]),
        "doc_name":     body.get("doc_name", ""),
        "summary":      summary,
        "entities":     json.dumps(entities_json, ensure_ascii=False),
        "category":     category.strip(),
        "worker_id":    WORKER_ID,
        "latency_ms":   str(latency)
    }
    dynamo.put_item(Item=item)
    cw.put_metric("ChunkLatencyMs", latency, WORKER_ID)
    print(f"[{WORKER_ID}] ✅ chunk {body['chunk_id']} — {latency}ms")


def run() -> None:
    """Loop principal: consome SQS via long polling."""
    print(f"[{WORKER_ID}] Iniciado. Aguardando mensagens na fila...")
    while True:
        resp = sqs.receive_message(
            QueueUrl=QUEUE_URL,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=10  # long polling
        )
        msgs = resp.get("Messages", [])
        if not msgs:
            print(f"[{WORKER_ID}] Fila vazia, aguardando...")
            continue

        msg = msgs[0]
        try:
            body = json.loads(msg["Body"])
            print(f"[{WORKER_ID}] Processando chunk {body['chunk_id']}...")
            process_chunk(body)
            # Deleta da fila após sucesso
            sqs.delete_message(
                QueueUrl=QUEUE_URL,
                ReceiptHandle=msg["ReceiptHandle"]
            )
        except Exception as e:
            print(f"[{WORKER_ID}] ❌ Erro: {e}")
            # Não deleta — SQS recolocará na fila
            # Após 3 tentativas vai para a DLQ automaticamente


if __name__ == "__main__":
    run()
