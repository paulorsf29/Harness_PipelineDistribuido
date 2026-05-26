"""
Reducer — fase REDUCE do pipeline.
Agrega todos os chunks processados de um documento,
consolidando resumos, entidades e categorias em um
JSON estruturado salvo no S3.
"""
import boto3
import json
import os
from collections import defaultdict
from boto3.dynamodb.conditions import Key

TABLE_NAME = os.getenv("DYNAMO_TABLE", "chunks-results")
S3_OUTPUT  = os.getenv("S3_OUTPUT",   "pdfs-output-lab-paulo")
DOC_ID     = os.getenv("DOC_ID", "")
REGION     = "us-east-1"

dynamo = boto3.resource("dynamodb", region_name=REGION).Table(TABLE_NAME)
s3     = boto3.client("s3", region_name=REGION)


def reduce_document(doc_id: str) -> dict:
    """Agrega todos os chunks de um documento."""
    resp  = dynamo.query(
        KeyConditionExpression=Key("doc_id").eq(doc_id)
    )
    items = sorted(resp["Items"],
                   key=lambda x: int(x["chunk_idx"]))

    if not items:
        print(f"Nenhum chunk encontrado para {doc_id}")
        return {}

    summaries     = [i["summary"] for i in items]
    categories    = defaultdict(int)
    all_entities  = []
    total_latency = 0

    for item in items:
        categories[item["category"]] += 1
        total_latency += int(item.get("latency_ms", 0))
        try:
            ents = json.loads(item.get("entities", "{}"))
            all_entities.extend(ents.get("entidades", []))
        except Exception:
            pass

    # Deduplica entidades por texto
    unique_entities = list(
        {e["texto"]: e for e in all_entities}.values()
    )

    result = {
        "doc_id":         doc_id,
        "doc_name":       items[0].get("doc_name", ""),
        "total_chunks":   len(items),
        "resumo_geral":   " ".join(summaries),
        "entidades":      unique_entities,
        "categorias":     dict(categories),
        "avg_latency_ms": total_latency // len(items),
        "workers_usados": list({i["worker_id"] for i in items})
    }

    key = f"results/{doc_id}.json"
    s3.put_object(
        Bucket=S3_OUTPUT,
        Key=key,
        Body=json.dumps(result, ensure_ascii=False, indent=2),
        ContentType="application/json"
    )

    print(f"\n✅ Resultado salvo em s3://{S3_OUTPUT}/{key}")
    print(f"   Chunks processados : {len(items)}")
    print(f"   Workers usados     : {result['workers_usados']}")
    print(f"   Latência média     : {result['avg_latency_ms']}ms")
    print(f"   Categorias         : {result['categorias']}")
    return result


if __name__ == "__main__":
    if not DOC_ID:
        print("Erro: defina a variável DOC_ID")
        print("Exemplo: export DOC_ID=xxxx && python3 reducer.py")
    else:
        reduce_document(DOC_ID)
