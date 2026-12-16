set -euo pipefail
install() {
  local name=$1 url=$2 chart=$3 version=$4
  shift 4
  helm upgrade --install "$name" "$chart" --repo "$url" --version "$version" \
      --namespace "$name" --create-namespace --wait --timeout 6m "$@"
}
case "$1" in
  spark) install spark-operator https://kubeflow.github.io/spark-operator spark-operator 2.1.1 --set webhook.enable=false ;;
  flink) install flink-operator https://archive.apache.org/dist/flink/flink-kubernetes-operator-1.11.0/ flink-kubernetes-operator 1.11.0 --set webhook.create=false --set 'watchNamespaces={default}' ;;
  keda) install keda https://kedacore.github.io/charts keda 2.17.0 ;;
esac
