#!/bin/bash
# start_workers.sh — Inicia os dois workers em background
# Uso: ./scripts/start_workers.sh IP1 IP2
# Pré-requisito: credenciais AWS exportadas e chave em /tmp/lab-key.pem

set -e
IP1=${1:?"Forneça IP do worker-1 como primeiro argumento"}
IP2=${2:?"Forneça IP do worker-2 como segundo argumento"}
KEY=${3:-"/tmp/lab-key.pem"}

SSH="ssh -i $KEY -o StrictHostKeyChecking=no"

echo "=== Iniciando Worker 1 em $IP1 ==="
$SSH ec2-user@$IP1 "cat > /tmp/run_worker.sh << SCRIPT
#!/bin/bash
export AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID
export AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY
export AWS_SESSION_TOKEN=$AWS_SESSION_TOKEN
export AWS_DEFAULT_REGION=us-east-1
export WORKER_ID=worker-1
cd ~/pipeline/src
python3 -u worker.py
SCRIPT
nohup bash /tmp/run_worker.sh > /tmp/worker1.log 2>&1 & echo 'Worker 1 iniciado'"

echo "=== Iniciando Worker 2 em $IP2 ==="
$SSH ec2-user@$IP2 "cat > /tmp/run_worker.sh << SCRIPT
#!/bin/bash
export AWS_ACCESS_KEY_ID=$AWS_ACCESS_KEY_ID
export AWS_SECRET_ACCESS_KEY=$AWS_SECRET_ACCESS_KEY
export AWS_SESSION_TOKEN=$AWS_SESSION_TOKEN
export AWS_DEFAULT_REGION=us-east-1
export WORKER_ID=worker-2
cd ~/pipeline/src
python3 -u worker.py
SCRIPT
nohup bash /tmp/run_worker.sh > /tmp/worker2.log 2>&1 & echo 'Worker 2 iniciado'"

echo ""
echo "✅ Ambos workers iniciados!"
echo "Monitorar logs:"
echo "  $SSH ec2-user@$IP1 'tail -f /tmp/worker1.log'"
echo "  $SSH ec2-user@$IP2 'tail -f /tmp/worker2.log'"
