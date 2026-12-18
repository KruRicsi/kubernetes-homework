set -euo pipefail

RELEASE="yfs0b1"
NAMESPACE="yfs0b1"
CHART_DIR="$(cd "$(dirname "$0")" && pwd)/helm/webapp"

if ! command -v helm >/dev/null 2>&1; then
  echo "ERROR: helm is not installed or not on PATH." >&2
  echo "Install Helm: https://helm.sh/docs/intro/install/" >&2
  exit 1
fi

echo ">> Using chart: ${CHART_DIR}"
echo ">> Release: ${RELEASE}  Namespace: ${NAMESPACE}"

helm upgrade --install "${RELEASE}" "${CHART_DIR}" \
  --namespace "${NAMESPACE}" \
  --create-namespace \
  --wait \
  --timeout 5m

echo
echo ">> Helm release status:"
helm status "${RELEASE}" --namespace "${NAMESPACE}"

echo
echo ">> Workloads:"
kubectl get all -n "${NAMESPACE}"
