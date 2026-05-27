# Pipeline Distribuído de Análise de Documentos

## Descrição
Sistema distribuído que processa documentos em paralelo usando múltiplos workers EC2,
filas SQS e modelo de linguagem Llama 3.2 1B via Ollama.

## Arquitetura
Orquestrador → SQS (chunks-queue) → Workers EC2 (x2) → DynamoDB → Reducer → S3

## Infraestrutura AWS
- EC2: 2x t3.medium (worker-1, worker-2)
- SQS: chunks-queue + chunks-dlq (Dead Letter Queue)
- DynamoDB: chunks-results
- S3: pdfs-input-lab-paulo / pdfs-output-lab-paulo
- CloudWatch: métricas de latência por worker

## Modelo de Linguagem
- Modelo: Llama 3.2 1B via Ollama (SLM auto-hospedado)
- Modo: CPU-only em t3.medium
- Performance: ~67s por chunk (3 chamadas LLM por chunk)

## Como executar

### 1. Configurar credenciais
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_SESSION_TOKEN=...
export AWS_DEFAULT_REGION=us-east-1

### 2. Iniciar workers nas instâncias EC2
ssh ec2-user@WORKER_1_IP "nohup python3 ~/pipeline/src/worker.py &"
ssh ec2-user@WORKER_2_IP "nohup python3 ~/pipeline/src/worker.py &"

### 3. Enviar documento para processamento
cd ~/pipeline/src && python3 orchestrator.py

### 4. Agregar resultados
export DOC_ID=SEU_DOC_ID
python3 reducer.py

## Resultados
- Throughput: 4 chunks em ~4 minutos com 2 workers paralelos
- Escalabilidade: throughput aumenta linearmente com número de workers
- Tolerância a falhas: DLQ captura mensagens com falha após 3 tentativas

## Prompts
Ver diretório /prompts/ para system prompts versionados:
- system_summarize.txt (v1.0)
- system_entities.txt (v1.0)  
- system_classify.txt (v1.0)
