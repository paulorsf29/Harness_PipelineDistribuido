# Pipeline Distribuído de Análise de Documentos

> **Ciência da Computação — Programação Distribuída e Paralela | 2º Bimestre 2026**  
> Aluno: Paulo Ricardo Silva Fonseca  
> Tema 1: Pipeline distribuído de análise de documentos

---

## Visão Geral

Sistema distribuído que recebe PDFs, divide em chunks e distribui o processamento entre **dois workers EC2 paralelos**. Cada worker usa o modelo de linguagem **Llama 3.2 1B via Ollama** para gerar resumo, extrair entidades e classificar cada trecho. Um reducer consolida os resultados em um JSON estruturado salvo no S3.

```
PDF → S3 → Orquestrador → SQS → [Worker 1 || Worker 2] → DynamoDB → Reducer → S3
```

---

## Arquitetura

```
pdfs-input-lab-paulo (S3)
        ↓
  orchestrator.py          ← chunking 1500 chars + overlap 200
        ↓
  chunks-queue (SQS)       ← mensagens independentes por chunk
     ↓         ↓
 Worker 1    Worker 2      ← EC2 t3.medium, PARALELISMO REAL
 Ollama      Ollama        ← Llama 3.2 1B, CPU-only
     ↓         ↓
  chunks-results (DynamoDB) ← estado compartilhado distribuído
        ↓
    reducer.py             ← agrega resumos, entidades, categorias
        ↓
pdfs-output-lab-paulo (S3) ← JSON final estruturado
        ↓
  CloudWatch               ← métricas de latência por worker
```

---

## Estrutura do Repositório

```
pipeline-distribuido-aws/
├── README.md
├── .gitignore
│
├── prompts/                        ← system prompts VERSIONADOS (separados do código)
│   ├── system_summarize.txt        v1.0
│   ├── system_entities.txt         v1.0
│   └── system_classify.txt         v1.0
│
├── src/                            ← código da aplicação
│   ├── orchestrator.py             ← divide docs e envia para SQS
│   ├── worker.py                   ← consome SQS, chama LLM, salva DynamoDB
│   ├── reducer.py                  ← agrega resultados em JSON final
│   ├── llm_client.py               ← cliente Ollama com retry/backoff
│   ├── cloudwatch_metrics.py       ← métricas de latência
│   └── process_pdf.py              ← lê PDFs do S3 e envia chunks para fila
│
├── infra/                          ← infraestrutura como código
│   ├── cloudformation.yaml         ← template CloudFormation completo
│   └── setup_ec2.sh                ← script de bootstrap das instâncias EC2
│
├── scripts/                        ← scripts de deploy e operação
│   ├── deploy.sh                   ← cria toda a infraestrutura do zero
│   ├── start_workers.sh            ← inicia os dois workers
│   ├── run_pipeline.sh             ← executa pipeline completo em um PDF
│   └── teardown.sh                 ← destrói todos os recursos AWS
│
└── tests/
    ├── test_chunking.py            ← testes unitários do chunking
    ├── test_llm_client.py          ← testes do cliente LLM com mock
    └── sample_docs/
        └── sample_texto.txt        ← documento de exemplo para testes
```

---

## Pré-requisitos

- Conta AWS Academy Learner Lab ativa
- Python 3.8+
- AWS CLI configurado com credenciais do lab
- Git

---

## Como Reproduzir o Experimento

### 1. Clonar o repositório

```bash
git clone https://github.com/SEU_USUARIO/pipeline-distribuido-aws.git
cd pipeline-distribuido-aws
```

### 2. Configurar credenciais AWS

```bash
export AWS_ACCESS_KEY_ID=COLE_AQUI
export AWS_SECRET_ACCESS_KEY=COLE_AQUI
export AWS_SESSION_TOKEN=COLE_AQUI
export AWS_DEFAULT_REGION=us-east-1
```

### 3. Criar toda a infraestrutura (uma única vez)

```bash
chmod +x scripts/deploy.sh
./scripts/deploy.sh
```

O script cria automaticamente: S3, SQS, DynamoDB, IAM Role, Security Group e instâncias EC2.

### 4. Instalar Ollama nos workers (uma única vez)

```bash
# Pegar IPs das instâncias
aws ec2 describe-instances \
  --filters "Name=instance-state-name,Values=running" \
  --query "Reservations[].Instances[].[Tags[?Key=='Name'].Value|[0],PublicIpAddress]" \
  --output table

# Executar bootstrap em cada worker
ssh -i vockey.pem ec2-user@IP_WORKER_1 "bash -s" < infra/setup_ec2.sh
ssh -i vockey.pem ec2-user@IP_WORKER_2 "bash -s" < infra/setup_ec2.sh
```

### 5. Iniciar os workers

```bash
export IP1=IP_DO_WORKER_1
export IP2=IP_DO_WORKER_2
chmod +x scripts/start_workers.sh
./scripts/start_workers.sh $IP1 $IP2
```

### 6. Processar um PDF

```bash
chmod +x scripts/run_pipeline.sh
./scripts/run_pipeline.sh $IP1 /caminho/para/documento.pdf
```

### 7. Ver o resultado

```bash
aws s3 ls s3://pdfs-output-lab-paulo/results/
aws s3 cp s3://pdfs-output-lab-paulo/results/DOC_ID.json - | python3 -m json.tool
```

---

## Modelo de Linguagem (SLM Auto-Hospedado)

| Parâmetro | Valor |
|---|---|
| Modelo | Llama 3.2 1B (Meta) |
| Servidor | Ollama |
| Modo | CPU-only em t3.medium |
| Tamanho | ~1.3 GB (quantização Q4) |
| Endpoint | http://localhost:11434/api/chat |
| Latência média | ~67s por chunk (3 chamadas LLM) |

> **Bônus:** uso de SLM auto-hospedado vale +10 pontos no critério de inovação.

---

## Infraestrutura AWS

| Serviço | Recurso | Configuração |
|---|---|---|
| EC2 | worker-1, worker-2 | t3.medium, Amazon Linux 2023 |
| SQS | chunks-queue | Visibility Timeout: 120s |
| SQS | chunks-dlq | Dead Letter Queue, max 3 recebimentos |
| DynamoDB | chunks-results | PAY_PER_REQUEST, PK: doc_id + SK: chunk_id |
| S3 | pdfs-input-lab-paulo | Bucket de entrada |
| S3 | pdfs-output-lab-paulo | Bucket de saída |
| CloudWatch | PipelineAnalise | Namespace de métricas |
| IAM | WorkerRole | Permissões SQS + S3 + DynamoDB + CloudWatch |

---

## Resultados Obtidos

| Métrica | Teste 1 (texto) | Teste 2 (PDF real) |
|---|---|---|
| Documento | texto_exemplo.txt | transformer.pdf (arXiv 1706.03762) |
| Tamanho | ~2KB | 2.2 MB, 15 páginas |
| Chunks gerados | 4 | 31 |
| Chunks processados | 4 | 25 |
| Workers usados | worker-1 e worker-2 | worker-1 e worker-2 |
| Latência média | 67.590ms | 198.300ms |
| Speedup vs sequencial | ~1.96x | ~1.85x |
| Taxa de erro | 0% | 0% (2 retries por timeout) |

---

## Ferramenta de IA Utilizada

Este projeto utilizou **Claude (Anthropic)** como assistente de desenvolvimento para:
- Arquitetura do sistema distribuído
- Geração e revisão dos scripts Python
- Depuração de erros de configuração AWS
- Documentação técnica

Conforme instrução da atividade: *"TODA ferramenta ou IA utilizada deve ser justificada."*
