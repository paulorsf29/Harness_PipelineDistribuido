#!/bin/bash
# setup_ec2.sh — Bootstrap das instâncias EC2 workers
# Executar via: ssh ec2-user@IP "bash -s" < infra/setup_ec2.sh

set -e
echo "=== Instalando dependências ==="
sudo dnf update -y
sudo dnf install -y python3 python3-pip git

echo "=== Instalando Ollama ==="
curl -fsSL https://ollama.com/install.sh | sh
sudo systemctl enable ollama
sudo systemctl start ollama
sleep 5

echo "=== Baixando modelo Llama 3.2 1B ==="
ollama pull llama3.2:1b

echo "=== Instalando dependências Python ==="
pip3 install boto3 requests pypdf --quiet

echo "=== Testando modelo ==="
ollama run llama3.2:1b "Responda em uma frase: O que é MapReduce?"

echo "✅ Worker pronto!"
