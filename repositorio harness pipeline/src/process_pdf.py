"""
Leitor de PDF — roda dentro dos workers EC2 (Python 3.9).
O terminal do AWS Academy usa Python 3.7 que causa segfault
ao ler PDFs, por isso este script é executado via SSH nos workers.
"""
import boto3
import json
import uuid
import sys
import subprocess

QUEUE_URL  = "https://sqs.us-east-1.amazonaws.com/609331005234/chunks-queue"
S3_INPUT   = "pdfs-input-lab-paulo"
CHUNK_SIZE = 1500
OVERLAP    = 200

sqs = boto3.client("sqs", region_name="us-east-1")
s3  = boto3.client("s3",  region_name="us-east-1")


def chunk_text(text: str, size: int = CHUNK_SIZE,
               overlap: int = OVERLAP) -> list:
    chunks, i = [], 0
    while i < len(text):
        chunks.append(text[i:i+size])
        i += size - overlap
    return chunks


def extract_pdf(s3_key: str) -> str:
    """Baixa PDF do S3 e extrai texto via pypdf."""
    from pypdf import PdfReader
    local = f"/tmp/pdf_{uuid.uuid4().hex[:8]}.pdf"
    subprocess.run(
        ["aws", "s3", "cp", f"s3://{S3_INPUT}/{s3_key}", local],
        capture_output=True
    )
    reader = PdfReader(local)
    text = " ".join(p.extract_text() or "" for p in reader.pages)
    import os
    os.remove(local)
    return text


# Listar PDFs do S3
result = s3.list_objects_v2(Bucket=S3_INPUT)
pdfs   = [o["Key"] for o in result.get("Contents", [])
          if o["Key"].endswith(".pdf")]

if not pdfs:
    print("Nenhum PDF no bucket S3!")
    sys.exit(1)

all_ids = []
for key in pdfs:
    print(f"Processando {key}...")
    text = extract_pdf(key)
    print(f"  {len(text)} caracteres extraídos")
    if len(text) < 100:
        print("  Texto muito curto, pulando")
        continue

    doc_id = str(uuid.uuid4())
    chunks = chunk_text(text)
    print(f"  {len(chunks)} chunks gerados")

    for idx, chunk in enumerate(chunks):
        sqs.send_message(QueueUrl=QUEUE_URL, MessageBody=json.dumps({
            "doc_id":       doc_id,
            "doc_name":     key,
            "chunk_id":     f"{doc_id}_{idx}",
            "chunk_idx":    idx,
            "total_chunks": len(chunks),
            "text":         chunk
        }))

    all_ids.append((key, doc_id))
    print(f"  doc_id: {doc_id}")

print(f"\n✅ {len(all_ids)} PDFs enviados para a fila!")
for name, did in all_ids:
    print(f"  {name}: {did}")
