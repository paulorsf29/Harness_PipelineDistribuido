#!/bin/bash
# run_pipeline.sh — Executa pipeline completo em um PDF
# Uso: ./scripts/run_pipeline.sh IP_WORKER1 /caminho/para/arquivo.pdf
# Pré-requisito: workers já iniciados via start_workers.sh

set -e
IP1=${1:?"Forneça IP do worker-1"}
PDF=${2:?"Forneça caminho do PDF"}
KEY=${3:-"/tmp/lab-key.pem"}
S3_INPUT="pdfs-input-lab-paulo"

SSH="ssh -i $KEY -o StrictHostKeyChecking=no"

echo "=== [1/4] Enviando PDF para S3 ==="
FILENAME=$(basename $PDF)
aws s3 cp $PDF s3://$S3_INPUT/$FILENAME
echo "  Enviado: s3://$S3_INPUT/$FILENAME"

echo "=== [2/4] Processando PDF no Worker 1 ==="
DOC_ID=$($SSH ec2-user@$IP1 \
  "export AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID; \
   export AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY; \
   export AWS_SESSION_TOKEN=$AWS_SESSION_TOKEN; \
   export AWS_DEFAULT_REGION=us-east-1; \
   cd ~/pipeline/src && python3 process_pdf.py" \
  | grep "doc_id:" | tail -1 | awk '{print $2}')

echo "  doc_id: $DOC_ID"

echo "=== [3/4] Aguardando workers processarem ==="
echo "  Monitorando... (Ctrl+C para parar de monitorar)"
echo "  Os workers continuam rodando em background."
sleep 10
$SSH ec2-user@$IP1 "tail -5 /tmp/worker1.log" 2>/dev/null || true

echo ""
echo "=== [4/4] Executar reducer quando workers terminarem ==="
echo ""
echo "Quando os logs mostrarem 'Fila vazia', execute:"
echo "  export DOC_ID=$DOC_ID"
echo "  cd src && python3 reducer.py"
echo ""
echo "Ver resultado:"
echo "  aws s3 cp s3://pdfs-output-lab-paulo/results/$DOC_ID.json - | python3 -m json.tool"
