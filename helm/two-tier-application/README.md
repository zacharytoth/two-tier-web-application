# Two-Tier Web Application - Helm Chart

Ez a Helm chart a kétrétegű Kubernetes webalkalmazás (Nginx frontend, Python Flask backend, terhelésgenerátor és HPA) összes erőforrását csomagolja és telepíti az `lrm2f8` namespace-be.

## Előfeltételek

- Futó Kubernetes klaszter (pl. Docker Desktop Kubernetes)
- Telepített Metrics Server a HPA CPU-alapú skálázásához
- `kubectl` és `helm` (v3 vagy v4)

## Chart felépítése

```text
helm/two-tier-application/
├── Chart.yaml
├── values.yaml
├── README.md
└── templates/
    ├── load.generator-configmap.yaml
    ├── load-generator-deployment.yaml
    ├── nginx-configmap.yaml
    ├── nginx-deployment.yaml
    ├── nginx-service.yaml
    ├── python-deployment.yaml
    ├── python-hpa.yaml
    └── python-service.yaml
```

A chart 8 Kubernetes erőforrást hoz létre:

- `nginx-config` ConfigMap (`default.conf` reverse proxy beállítás és `index.html`)
- `nginx-frontend` Deployment (`nginx:alpine`) és `NodePort` Service (`80:32267`)
- `python-backend` Deployment (`tzeki2005/python-homework:2.0`, `APP_MODE=server`) és `ClusterIP` Service (`8080 -> 5000`)
- `load-generator-config` ConfigMap és `python-load-generator` Deployment (`tzeki2005/python-homework:2.0`, `APP_MODE=load-generator`)
- `python-hpa` HorizontalPodAutoscaler (`2` és `5` replika között, `50%` cél CPU kihasználtsággal)

## Telepítés

A projekt gyökérkönyvtárából a mellékelt scripttel (Linuxon vagy Windows alatt Git Bashben):

```bash
./deploy.sh
```

Vagy kézzel, lépésenként:

```bash
# Chart ellenőrzése
helm lint ./helm/two-tier-application

# Sablonok előnézete telepítés nélkül
helm template two-tier-app ./helm/two-tier-application --namespace lrm2f8

# Telepítés vagy frissítés
helm upgrade --install two-tier-app ./helm/two-tier-application \
  --namespace lrm2f8 \
  --create-namespace
```

## Ellenőrzés és frissítés

```bash
# Release és erőforrások állapota
helm list -n lrm2f8
helm status two-tier-app -n lrm2f8
kubectl get all,hpa -n lrm2f8

# Ténylegesen használt értékek listázása
helm get values two-tier-app -n lrm2f8 --all

# Frissítési előzmények
helm history two-tier-app -n lrm2f8
```

Konfiguráció módosításához írd át a kívánt értéket a `values.yaml` fájlban, vagy add meg parancssorból (`--set`), majd futtasd újra a `./deploy.sh` vagy a `helm upgrade` parancsot:

```bash
helm upgrade two-tier-app ./helm/two-tier-application \
  -n lrm2f8 \
  --set loadGenerator.config.requestInterval="5"
```

## Eltávolítás

```bash
helm uninstall two-tier-app -n lrm2f8
```

Az eltávolítás minden, a chart által létrehozott erőforrást töröl (Deploymentek, Service-ek, ConfigMapek, HPA, ReplicaSetek, Podok). Maga az `lrm2f8` namespace biztonsági okokból megmarad, így az alkalmazás bármikor újratelepíthető ugyanazzal a `./deploy.sh` scripttel.