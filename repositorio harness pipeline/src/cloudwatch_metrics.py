import boto3

cw = boto3.client("cloudwatch", region_name="us-east-1")


def put_metric(metric_name: str, value: float, worker_id: str):
    """Envia métrica de latência para o CloudWatch."""
    try:
        cw.put_metric_data(
            Namespace="PipelineAnalise",
            MetricData=[{
                "MetricName": metric_name,
                "Value": value,
                "Unit": "Milliseconds" if "Latency" in metric_name else "Count",
                "Dimensions": [{"Name": "WorkerID", "Value": worker_id}]
            }]
        )
    except Exception as e:
        print(f"[CW] Erro ao enviar métrica: {e}")
