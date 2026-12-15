# webapp Helm chart

Packages the complete two-tier web application:

| Resource | Template |
|---|---|
| Python backend Deployment | `python-deployment.yaml` |
| Python backend Service (ClusterIP) | `python-service.yaml` |
| Python HPA | `python-hpa.yaml` |
| Nginx Deployment | `nginx-deployment.yaml` |
| Nginx Service (NodePort) | `nginx-service.yaml` |
| Nginx ConfigMap (config + HTML) | `nginx-configmap.yaml` |
| Load-generator Deployment | `load-generator-deployment.yaml` |
| Load-generator ConfigMap | `load-generator-configmap.yaml` |

The namespace is **not** a chart resource; create it with Helm's
`--create-namespace` (see `deploy.sh`).

## Install / upgrade

helm upgrade --install yfs0b1 ../../helm/webapp --namespace yfs0b1 --create-namespace

