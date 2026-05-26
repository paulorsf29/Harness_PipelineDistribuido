#!/bin/bash
# deploy.sh — Cria toda a infraestrutura AWS do zero
# Uso: ./scripts/deploy.sh
# Pré-requisito: credenciais AWS exportadas

set -e
REGION="us-east-1"
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)

echo "=== Conta: $ACCOUNT | Região: $REGION ==="

# ── S3 ────────────────────────────────────────────────────────────────
echo "[1/6] Criando buckets S3..."
aws s3 mb s3://pdfs-input-lab-paulo  --region $REGION 2>/dev/null || echo "  já existe"
aws s3 mb s3://pdfs-output-lab-paulo --region $REGION 2>/dev/null || echo "  já existe"

# ── SQS ───────────────────────────────────────────────────────────────
echo "[2/6] Criando filas SQS..."
aws sqs create-queue --queue-name chunks-dlq --region $REGION > /dev/null 2>&1 || echo "  DLQ já existe"

DLQ_ARN="arn:aws:sqs:$REGION:$ACCOUNT:chunks-dlq"
aws sqs create-queue \
  --queue-name chunks-queue \
  --attributes "{
    \"VisibilityTimeout\": \"120\",
    \"RedrivePolicy\": \"{\\\"deadLetterTargetArn\\\":\\\"$DLQ_ARN\\\",\\\"maxReceiveCount\\\":\\\"3\\\"}\"
  }" \
  --region $REGION > /dev/null 2>&1 || echo "  fila principal já existe"

# ── DynamoDB ───────────────────────────────────────────────────────────
echo "[3/6] Criando tabela DynamoDB..."
aws dynamodb create-table \
  --table-name chunks-results \
  --attribute-definitions \
    AttributeName=doc_id,AttributeType=S \
    AttributeName=chunk_id,AttributeType=S \
  --key-schema \
    AttributeName=doc_id,KeyType=HASH \
    AttributeName=chunk_id,KeyType=RANGE \
  --billing-mode PAY_PER_REQUEST \
  --region $REGION > /dev/null 2>&1 || echo "  tabela já existe"

# ── IAM ────────────────────────────────────────────────────────────────
echo "[4/6] Criando IAM Role..."
cat > /tmp/trust-policy.json << 'EOF'
{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"ec2.amazonaws.com"},"Action":"sts:AssumeRole"}]}
EOF

aws iam create-role --role-name WorkerRole \
  --assume-role-policy-document file:///tmp/trust-policy.json > /dev/null 2>&1 || echo "  role já existe"

for policy in AmazonSQSFullAccess AmazonS3FullAccess AmazonDynamoDBFullAccess CloudWatchFullAccess; do
  aws iam attach-role-policy --role-name WorkerRole \
    --policy-arn arn:aws:iam::aws:policy/$policy 2>/dev/null || true
done

aws iam create-instance-profile --instance-profile-name WorkerProfile > /dev/null 2>&1 || true
aws iam add-role-to-instance-profile \
  --instance-profile-name WorkerProfile --role-name WorkerRole 2>/dev/null || true

# ── EC2 ────────────────────────────────────────────────────────────────
echo "[5/6] Criando instâncias EC2..."
VPC_ID=$(aws ec2 describe-vpcs \
  --filters "Name=isDefault,Values=true" \
  --query "Vpcs[0].VpcId" --output text)

SG_ID=$(aws ec2 describe-security-groups \
  --filters "Name=group-name,Values=workers-sg" \
  --query "SecurityGroups[0].GroupId" --output text 2>/dev/null)

if [ "$SG_ID" == "None" ] || [ -z "$SG_ID" ]; then
  SG_ID=$(aws ec2 create-security-group \
    --group-name workers-sg \
    --description "Workers security group" \
    --vpc-id $VPC_ID \
    --query "GroupId" --output text)
  aws ec2 authorize-security-group-ingress \
    --group-id $SG_ID --protocol tcp --port 22 --cidr 0.0.0.0/0
fi

AMI_ID=$(aws ec2 describe-images \
  --owners amazon \
  --filters "Name=name,Values=al2023-ami-*-x86_64" "Name=state,Values=available" \
  --query "sort_by(Images, &CreationDate)[-1].ImageId" --output text)

for worker in worker-1 worker-2; do
  EXISTS=$(aws ec2 describe-instances \
    --filters "Name=tag:Name,Values=$worker" "Name=instance-state-name,Values=running,pending" \
    --query "Reservations[0].Instances[0].InstanceId" --output text)
  if [ "$EXISTS" == "None" ] || [ -z "$EXISTS" ]; then
    aws ec2 run-instances \
      --image-id $AMI_ID --instance-type t3.medium \
      --key-name vockey --security-group-ids $SG_ID \
      --iam-instance-profile Name=WorkerProfile \
      --tag-specifications "ResourceType=instance,Tags=[{Key=Name,Value=$worker}]" \
      --query "Instances[0].InstanceId" --output text
    echo "  $worker criado"
  else
    echo "  $worker já existe: $EXISTS"
  fi
done

echo "[6/6] Aguardando instâncias iniciarem..."
aws ec2 wait instance-running \
  --filters "Name=tag:Name,Values=worker-1,worker-2"

echo ""
echo "✅ Infraestrutura criada!"
aws ec2 describe-instances \
  --filters "Name=instance-state-name,Values=running" \
  --query "Reservations[].Instances[].[Tags[?Key=='Name'].Value|[0],PublicIpAddress]" \
  --output table
