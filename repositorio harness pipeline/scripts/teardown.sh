#!/bin/bash
# teardown.sh — Remove todos os recursos AWS criados pelo projeto
# ATENÇÃO: Isso deleta TUDO. Use apenas ao final do projeto.
# Uso: ./scripts/teardown.sh

read -p "Tem certeza que deseja remover todos os recursos? (sim/nao): " confirm
if [ "$confirm" != "sim" ]; then
  echo "Operação cancelada."
  exit 0
fi

echo "=== Terminando instâncias EC2 ==="
INSTANCES=$(aws ec2 describe-instances \
  --filters "Name=tag:Name,Values=worker-1,worker-2" \
            "Name=instance-state-name,Values=running,pending,stopped" \
  --query "Reservations[].Instances[].InstanceId" \
  --output text)
if [ -n "$INSTANCES" ]; then
  aws ec2 terminate-instances --instance-ids $INSTANCES
  echo "  Instâncias terminadas: $INSTANCES"
fi

echo "=== Esvaziando e deletando buckets S3 ==="
aws s3 rm s3://pdfs-input-lab-paulo  --recursive 2>/dev/null || true
aws s3 rm s3://pdfs-output-lab-paulo --recursive 2>/dev/null || true
aws s3 rb s3://pdfs-input-lab-paulo  --force 2>/dev/null || true
aws s3 rb s3://pdfs-output-lab-paulo --force 2>/dev/null || true

echo "=== Deletando filas SQS ==="
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
aws sqs delete-queue \
  --queue-url "https://sqs.us-east-1.amazonaws.com/$ACCOUNT/chunks-queue" 2>/dev/null || true
aws sqs delete-queue \
  --queue-url "https://sqs.us-east-1.amazonaws.com/$ACCOUNT/chunks-dlq" 2>/dev/null || true

echo "=== Deletando tabela DynamoDB ==="
aws dynamodb delete-table --table-name chunks-results 2>/dev/null || true

echo "✅ Recursos removidos!"
