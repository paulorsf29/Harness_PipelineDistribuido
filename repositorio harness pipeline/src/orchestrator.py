"""
Orquestrador — fase MAP do pipeline.
Divide documentos em chunks e envia para a fila SQS.
Estratégia: chunking por caracteres com sobreposição para
preservar coerência semântica entre chunks adjacentes.
"""
import boto3
import json
import uuid
import os
import sys

QUEUE_URL  = os.getenv("QUEUE_URL",
    "https://sqs.us-east-1.amazonaws.com/609331005234/chunks-queue")
S3_INPUT   = os.getenv("S3_INPUT", "pdfs-input-lab-paulo")
CHUNK_SIZE = 1500   # caracteres por chunk
OVERLAP    = 200    # sobreposição para coerência entre chunks
REGION     = "us-east-1"

sqs = boto3.client("sqs", region_name=REGION)
s3  = boto3.client("s3",  region_name=REGION)


def chunk_text(text: str, size: int = CHUNK_SIZE,
               overlap: int = OVERLAP) -> list:
    """
    Divide texto em chunks com sobreposição.
    A sobreposição evita cortar entidades e frases na fronteira.
    """
    chunks, i = [], 0
    while i < len(text):
        chunks.append(text[i:i+size])
        i += size - overlap
    return chunks


def process_document(text: str, doc_name: str) -> str:
    """Envia todos os chunks de um documento para a fila SQS."""
    doc_id = str(uuid.uuid4())
    chunks = chunk_text(text)
    print(f"[Orch] {doc_name}: {len(chunks)} chunks gerados")
    for idx, chunk in enumerate(chunks):
        msg = {
            "doc_id":       doc_id,
            "doc_name":     doc_name,
            "chunk_id":     f"{doc_id}_{idx}",
            "chunk_idx":    idx,
            "total_chunks": len(chunks),
            "text":         chunk
        }
        sqs.send_message(QueueUrl=QUEUE_URL,
                         MessageBody=json.dumps(msg))
    print(f"[Orch] {len(chunks)} mensagens enviadas! doc_id={doc_id}")
    return doc_id


if __name__ == "__main__":
    if "--s3" in sys.argv:
        # Processar todos os PDFs do bucket de entrada
        result = s3.list_objects_v2(Bucket=S3_INPUT)
        doc_ids = []
        for obj in result.get("Contents", []):
            if obj["Key"].endswith(".pdf"):
                print(f"[Orch] Processando {obj['Key']} via worker...")
                # Leitura de PDF feita pelo process_pdf.py nos workers
        print("Use process_pdf.py para processar PDFs (requer Python 3.9+)")
    else:
        # Texto de exemplo para testes rápidos
        sample = """
        MapReduce é um modelo de programação para processamento de grandes
        volumes de dados em clusters distribuídos. Foi desenvolvido pelo Google
        e publicado em 2004. O modelo consiste em duas funções: Map e Reduce.
        """ * 5
        doc_id = process_document(sample, "texto_exemplo.txt")
        print(f"\n✅ doc_id para o reducer: {doc_id}")
