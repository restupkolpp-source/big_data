set -euo pipefail
kubectl apply -f kubernetes/storage.yaml
kubectl rollout status statefulset/kafka --timeout=300s
kubectl rollout status statefulset/redis --timeout=180s
kubectl apply -f kubernetes/api.yaml
kubectl rollout status deployment/risk --timeout=180s
kubectl apply -f kubernetes/audit.yaml
kubectl apply -f kubernetes/flink.yaml
kubectl apply -f kubernetes/spark.yaml
kubectl create --dry-run=client -f kubernetes/gpu-job.yaml
kubectl rollout status deployment/audit --timeout=180s
for i in {1..10}; do
    curl -fsS --max-time 30 -XPOST http://accidents06-worker:30080/replay | grep '"pending": 0'
done
kubectl wait --for=jsonpath='{.status.applicationState.state}'=COMPLETED sparkapplication/cards --timeout=5m
kubectl logs cards-driver 2>&1 | grep -E '^RESULT|^JVM'
kubectl get hpa
kubectl get pods -A
for i in {1..90}; do
    if [ "$(kubectl exec redis-0 -- redis-cli hlen predictions)" = 4000 ]; then exit 0; fi
    sleep 2
done
exit 1
