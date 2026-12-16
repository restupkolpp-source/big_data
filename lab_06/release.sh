set -euo pipefail
candidate=${1:-accidents06-risk:v1}
stable=$(kubectl get deploy risk -o jsonpath='{.spec.template.spec.containers[0].image}')
cleanup() {
  kubectl delete deployment,service canary --ignore-not-found
}
trap cleanup EXIT
sed -e 's/replicas: 2/replicas: 1/' -e 's/name: risk/name: canary/g' \
    -e 's/app: risk/app: canary/g' -e 's/30080/30081/' -e '/externalTrafficPolicy/d' \
    -e "s|image: accidents06-risk:v1|image: $candidate|" kubernetes/api.yaml | kubectl apply -f -
kubectl rollout status deployment/canary --timeout=90s
sleep 3
if ! python3 canary.py; then
  echo "Rollback: removing candidate, stable remains $stable"
  exit 1
fi
if ! kubectl set image deployment/risk risk="$candidate" ||
   ! kubectl rollout status deployment/risk --timeout=90s ||
   ! curl --retry 3 -fsS http://accidents06-worker:30080/; then
  kubectl set image deployment/risk risk="$stable"
  kubectl rollout status deployment/risk --timeout=90s
  exit 1
fi
echo "Promoted $candidate"
