# Helm, ArgoCD and Kubernetes manifests

## 1. Rendered diff

Render the base and the change with the **same** values files, release name, namespace and Kubernetes version as the real Application:

```bash
helm template RELEASE CHART -n NAMESPACE -f VALUES --kube-version X.Y > rendered.yaml
diff -u base/rendered.yaml change/rendered.yaml
```

- Take the values from the ArgoCD Application, including inline `values`, `valuesObject` and `parameters`.
- Charts that use `lookup` or generate random secrets differ on every render. Render the base twice to find that noise.
- Every changed line should be explained by a claim. Look for changed selectors, `volumeClaimTemplates` and other immutable fields: they render fine and fail on upgrade.
- If you have a `chart-compat` skill (not part of this repo), use it for chart version bumps.

## 2. Run it in a local cluster

Keep it away from the user's real clusters. By default `kind` edits `~/.kube/config` and switches its context, so always give it a file of its own:

```bash
$P kind up --image kindest/node:vX.Y.Z             # prints: export KUBECONFIG=<run folder>/kubeconfig-prove-it
export KUBECONFIG=…                                # set it in every shell call
```

`kind up` writes the kubeconfig into the run folder, never `~/.kube/config`, refuses a cluster name that already exists, and stops if the context isn't `kind-prove-it`. It refuses to start Docker.

Pick the node image closest to the real cluster's version. If Docker isn't running, ask before starting it.

Then test the **upgrade**, because that's what production will do:

```bash
helm install RELEASE base/CHART   -n NAMESPACE --create-namespace -f VALUES --wait --timeout 5m
helm upgrade RELEASE change/CHART -n NAMESPACE -f VALUES --wait --timeout 5m
```

- Reduce replicas, storage and requests to fit a laptop, and list each reduction in the report.
- Install the CRDs it needs. Stub external secrets with fake values.
- **Pods being Ready is the start, not the proof.** Use the thing: send a request through the Service, run the job, read the metric.
- Save `kubectl get` and `describe` output, events, and the response from using it.

## Try to break it

- Delete a pod: does it recover?
- `helm rollback RELEASE 1 --wait`: does it go back?
- Run the upgrade twice. The second should change nothing.

## What kind can't show

Cloud load balancers, IAM roles for service accounts, real storage classes, node autoscaling, network policies (unless the CNI enforces them), and production-size load. List the relevant ones under Not covered.

## Clean up

```bash
$P kind down                                       # or $P finish, which does this too
```

Both delete only the clusters this run started.
