# FH-Rollen-Demo zur Vorführung am 10.–11.12.2026

Die bestehende Rollen-Demo ist unter `https://eg-aa-demo.machasing.com/dashboard` per HTTPS mit einem separaten Vorführzugang erreichbar. Der reguläre öffentliche Health-Check bleibt auf `https://eg-aa-backend.machasing.com/healthz`.

Der Proxy sperrt neue Demo-Anfragen ab **12.12.2026 um 00:00 Uhr (Wien)** automatisch. Danach die Vorführressourcen wie unten entfernen. Die interne Rollen-Demo bleibt per Port-Forward nutzbar.

## Einrichten

Im FH-Kontext `cloud-lab`, Namespace `grp-eg-aa`, ein Secret namens `eg-aa-demo-vorfuehrung` mit einem `auth`-Eintrag im htpasswd-Format bereitstellen. Zugangsdaten separat erzeugen und lokal verwahren. Anschließend `resources.yaml` anwenden, den Proxy mit `sidecar.patch.yaml` zum Deployment `eg-aa-dashboard-demo` hinzufügen und auf dessen Bereitschaft warten. Erst danach `ingress.yaml` anwenden. Die Vorführressourcen sind nicht in der regulären Kustomization enthalten.

## Abbauen

In Ubuntu mit FH-VPN aus dem Repo-Verzeichnis ausführen:

```bash
fh() {
  kubectl.exe --kubeconfig "$(wslpath -w "$HOME/.kube/cloud-lab")" \
    --context cloud-lab -n grp-eg-aa "$@"
}
fh delete ingress eg-aa-demo-vorfuehrung --ignore-not-found
fh patch deployment eg-aa-dashboard-demo --type=strategic \
  --patch-file "$(wslpath -w "$PWD/deploy/fh/demo-vorfuehrung/remove-sidecar.patch.yaml")"
fh rollout status deployment/eg-aa-dashboard-demo --timeout=120s
fh delete service,configmap,secret eg-aa-demo-vorfuehrung --ignore-not-found
```

Danach per Mobilfunk den Health-Check testen. Der Vorführlink soll keine Dashboard-Seite mehr liefern.
