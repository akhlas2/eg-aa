# Deployment

| Path                      | Content                                                                  |
| ------------------------- | ------------------------------------------------------------------------ |
| `compose.yaml`            | Local PostgreSQL, optionally the whole app in containers                 |
| `k8s/base/`               | Kubernetes resources shared by all clusters                              |
| `k8s/overlays/kind/`      | Local kind cluster, same quota and pod security as the lab               |
| `k8s/overlays/cloud-lab/` | FH lab cluster, namespace `grp-eg-aa`, Ingress `eg-aa-app.machasing.com` |

## What runs on the cluster

| Resource                                    | Purpose                                              | Limits                                |
| ------------------------------------------- | ---------------------------------------------------- | ------------------------------------- |
| Deployment `eg-aa-api` (2 replicas)         | API + dashboard                                      | 2 × 0.5 CPU / 384 MiB                 |
| StatefulSet `eg-aa-postgres` + 5 GiB volume | Database                                             | 1 CPU / 1 GiB                         |
| Job `eg-aa-migrate`                         | Database migrations before each rollout              | 0.5 CPU / 384 MiB (short)             |
| 3 CronJobs (suspended)                      | Import, forecast-position, trading                   | 0.5 CPU / 384 MiB each, while running |
| Ingress                                     | `https://eg-aa-app.machasing.com` (public internet!) | –                                     |

Group quota: 4 CPU, 8 GiB memory, 20 GiB storage, 30 pods. Rolling updates start the new pod before
stopping the old one, so leave headroom.

## Secrets (never in Git)

Both Secrets are created by hand, once per cluster. Generate a strong database password and use it in both:

```sh
DB_PASSWORD="$(openssl rand -hex 24)"
kubectl create secret generic eg-aa-postgres --from-literal=POSTGRES_PASSWORD="$DB_PASSWORD"

cp deploy/k8s/secrets.example.env deploy/k8s/secrets.env   # git-ignored
# edit secrets.env: put $DB_PASSWORD into DATABASE_URL, add the OctoMesh client credentials
kubectl create secret generic eg-aa-secrets --from-env-file=deploy/k8s/secrets.env
unset DB_PASSWORD
```

## Deploy to the lab cluster

Needs FH VPN (or eduroam) and your personal kubeconfig at `~/.kube/cloud-lab`.

```sh
export KUBECONFIG=~/.kube/cloud-lab
kubectl kustomize deploy/k8s/overlays/cloud-lab | less      # review what will change
kubectl delete job eg-aa-migrate --ignore-not-found          # a Job's template is immutable
kubectl apply -k deploy/k8s/overlays/cloud-lab
kubectl wait --for=condition=complete job/eg-aa-migrate --timeout=120s
kubectl rollout status deployment/eg-aa-api
```

One image serves the app, the CronJobs and the migration Job (different commands). It comes from
`ghcr.io/OWNER/eg-aa-api` (set OWNER and the tag in the overlay). GitHub's runners cannot reach the
cluster API (VPN only), so CI builds and pushes the image and the rollout is a manual step.

## Deploy to a local kind cluster

```sh
docker build -t eg-aa-api:dev .
kind load docker-image eg-aa-api:dev --name vsct
kubectl config set-context --current --namespace=eg-aa-local   # after the first apply
kubectl apply -k deploy/k8s/overlays/kind                       # then create the Secrets, see above
kubectl port-forward svc/eg-aa-api 8080:80
```
