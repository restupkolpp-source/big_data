set -euo pipefail
if ! kind get clusters | grep -qx accidents06; then
  kind create cluster --name accidents06 --image kindest/node:v1.32.2 --config kind.yml
fi
kind get kubeconfig --internal --name accidents06 > /root/.kube/config
chmod 600 /root/.kube/config
kubectl wait nodes --all --for=condition=Ready --timeout=180s
kubectl get nodes
kind load docker-image --nodes accidents06-worker,accidents06-worker2 --name accidents06 accidents06-risk:v1 accidents06-spark:v1
