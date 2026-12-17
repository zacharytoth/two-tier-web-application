# A Two-Tier Web Application with Nginx, Python, Kubernetes HPA and Helm
Tóth Zachary - LRM2F8

Namespace: `lrm2f8` | Klaszter: Docker Desktop Kubernetes (`v1.36.1`) | Repo: https://github.com/zacharytoth/two-tier-web-application

## Application overview

Az alkalmazás egy kétrétegű webes rendszer, ami Kubernetesben fut az `lrm2f8` namespace-ben, három Deploymentre bontva.

Az Nginx frontend (`nginx:alpine`, 1 replika) szolgálja ki a statikus `index.html` oldalt, és reverse proxyként továbbítja az `/api/` és `/health` kéréseket a backend Service (`http://python-backend:8080`) felé. A konfigurációt (`default.conf`) és a HTML fájlt az `nginx-config` ConfigMapből csatolja be, kívülről pedig egy NodePort típusú Service-en érhető el a 32267-es porton.

A Python Flask backend és a terhelésgenerátor ugyanazt a saját Docker image-et (`tzeki2005/python-homework`) használja, az `APP_MODE` környezeti változótól függ, melyik módban indul a konténer. `server` módban az 5000-es porton figyel egy ClusterIP Service (`python-backend:8080`) mögött, és négy végpontot kezel:

- `/api/message` (üdvözlő JSON válasz)
- `/api/info` (a válaszoló pod hostname-je és az app verziója)
- `/api/compute` (prímszámokat számol a megadott másodpercig CPU-terheléshez)
- `/health` (a readiness és liveness probe-okhoz)

`load-generator` módban a konténer a `load-generator-config` ConfigMapből olvassa ki a beállításokat, és `ThreadPoolExecutor` segítségével küld párhuzamos `/api/compute` kéréseket a backendnek.

## Architecture

```text
                       +-----------------------+
                       | ConfigMap:            |
                       | nginx-config          |
                       +-----------+-----------+
                                   | mount
                                   v
+------+  :32267   +---------------+---------------+
| User | --------> | nginx-frontend                |
+------+           | (NodePort :32267 -> Pod :80)  |
                   +---------------+---------------+
                                   | /api/*, /health
                                   v                  /api/compute
                   +---------------+---------------+                +-----------------------+
                   | python-backend Service        | <------------- | python-load-generator |
                   | (ClusterIP :8080 -> :5000)    |                | (Deployment)          |
                   +---------------+---------------+                +-----------+-----------+
                                   | load balancing                             ^
                                   v                                            | envFrom
                   +---------------+---------------+                +-----------+-----------+
                   | python-backend Pods           |                | ConfigMap:            |
                   | (Deployment, 2-5 replicas)    |                | load-generator-config |
                   +---------------+---------------+                +-----------------------+
                                   ^
                                   | scales (50% CPU)
                                   |                    metrics
                   +---------------+---------------+                +-----------------------+
                   | HPA: python-hpa               | <------------- | Metrics Server        |
                   | (min: 2, max: 5)              |                | (kube-system)         |
                   +-------------------------------+                +-----------------------+
```

## Docker image creation

A Python alkalmazás forráskódja a `python-app` mappában van, ebből készül a backend és a terhelésgenerátor közös image-e. A projekt gyökérkönyvtárából így buildelhető és tölthető fel Docker Hubra:

```bash
docker build -t tzeki2005/python-homework:1.0 ./python-app
docker push tzeki2005/python-homework:1.0
```

A rolling update teszthez a 2.0-s verzió ugyanígy készült el:

```bash
docker build -t tzeki2005/python-homework:2.0 ./python-app
docker push tzeki2005/python-homework:2.0
```

## Kubernetes deployment

A kézi telepítéshez használt manifestek a `k8s/` mappában találhatók. Lokális Docker Desktop Kubernetes klaszteren (`desktop-control-plane`, `v1.36.1`) a metrikákhoz és a HPA-hoz először telepíteni kell a Metrics Servert, és hozzáadni a `--kubelet-insecure-tls` argumentumot:

```bash
kubectl apply -f [https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml](https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml)
kubectl patch deployment metrics-server -n kube-system --type='json' \
  -p='[{"op": "add", "path": "/spec/template/spec/containers/0/args/-", "value": "--kubelet-insecure-tls"}]'
```

Ezután létre kell hozni a namespace-t és alkalmazni a manifesteket:

```bash
kubectl create namespace lrm2f8
kubectl apply -f k8s/
kubectl get pods -n lrm2f8
```

A lokális Docker Desktop hálózat miatt a frontend eléréséhez port forwardingot használtam (`http://localhost:8080`), klaszteren belül pedig a 32267-es NodePort is él:

```bash
kubectl port-forward svc/nginx-frontend 8080:80 -n lrm2f8
```

ConfigMap frissítés után (például a frontend `<title>` részének `V2`-re módosításakor) az alábbi parancsokkal lehet újraindítani a frontendet:

```bash
kubectl apply -f k8s/nginx-configmap.yaml
kubectl rollout restart deployment/nginx-frontend -n lrm2f8
kubectl rollout status deployment/nginx-frontend -n lrm2f8
```

## Load generation

A terhelésgenerátor beállításait a `load-generator-config` ConfigMap tartalmazza, amit a `python-load-generator` Deployment `envFrom` segítségével olvas be:

- `BACKEND_URL`: a cél backend Service címe (`http://python-backend:8080`)
- `REQUEST_INTERVAL`: várakozási idő másodpercben két kéréscsomag között
- `COMPUTE_DURATION`: ennyi másodpercig számol prímszámokat a backend egy kérés során
- `CONCURRENT_REQUESTS`: ennyi párhuzamos szálon futnak egyszerre a kérések a `ThreadPoolExecutor`-ban

A ConfigMap módosításával és a pod újraindításával három terhelési szintet teszteltem, közben `kubectl top pods -n lrm2f8` paranccsal figyeltem a fogyasztást:

| Terhelési szint | `REQUEST_INTERVAL` | `COMPUTE_DURATION` | `CONCURRENT_REQUESTS` | Mért CPU (2 backend pod) |
| :--- | :--- | :--- | :--- | :--- |
| Alacsony | `"5"` | `"1"` | `"1"` | 44m és 57m (26-27Mi RAM) |
| Közepes | `"1"` | `"5"` | `"3"` | 414m és 423m (27-36Mi RAM) |
| Magas | `"1"` | `"10"` | `"10"` | 500m és 502m (31-36Mi RAM) |

Magas terhelésnél mindkét backend pod elérte a beállított 500m-es CPU limitet, miközben az Nginx 0m CPU-n (15Mi RAM), a load generator pedig 2m és 13m között maradt. A logokban (`kubectl logs -f -l app=python-load-generator -n lrm2f8`) látszott, hogy a ClusterIP Service mindkét backend podhoz elosztotta a kéréseket.

## Resource management

Mindhárom Deploymentnél megadtam CPU és memória request/limit értékeket. 
A request azt a garantált mennyiséget jelenti, amit a Kubernetes lefoglal a podnak az ütemezéskor (a HPA is ehhez viszonyítva számolja a kihasználtságot), a limit pedig a felső korlát, amit a konténer nem léphet túl.

| Komponens | CPU request | Memória request | CPU limit | Memória limit |
| :--- | :--- | :--- | :--- | :--- |
| `python-backend` | 100m | 128Mi | 500m | 256Mi |
| `nginx-frontend` | 50m | 64Mi | 250m | 128Mi |
| `python-load-generator` | 50m | 64Mi | 200m | 128Mi |

## HPA

A `python-hpa` a `python-backend` Deploymentet skálázza 2 és 5 replika között, 50%-os cél CPU kihasználtsággal.

A működést három kísérletben ellenőriztem:

1. Minimum replikaszám (`REQUEST_INTERVAL="10"`, `COMPUTE_DURATION="1"`, `CONCURRENT_REQUESTS="1"`): a kihasználtság `1%/50%` lett (1m CPU podonként), a replikaszám maradt 2.
2. Felskálázás (`REQUEST_INTERVAL="1"`, `COMPUTE_DURATION="10"`, `CONCURRENT_REQUESTS="10"`): a CPU használat `204%/50%`-ra ugrott, a HPA felhúzta a backendet 5 podra. A `kubectl describe hpa -n lrm2f8` kimenetében a `ScalingLimited: True` (`TooManyReplicas`) mutatta, hogy a `maxReplicas: 5` korlát megfogta a további skálázást.
3. Visszaskálázás (a load generator 0 replikára állítva): a CPU kihasználtság `229%/50%`-ról gyorsan visszaesett `36%/50%`-ra, majd `1%/50%`-ra. A Kubernetes alapértelmezett 5 perces scale-down stabilizációs ablaka után a HPA visszavette a replikaszámot 5-ről 4-re, majd 2-re, 2 alá viszont nem ment a HPA konfigurációja miatt.

## Fault tolerance

A hibatűrést podok kézi törlésével teszteltem. A Deployment alatt futó ReplicaSet folyamatosan figyeli a futó podok számát, és törléskor azonnal indít egy újat, a Service pedig csak a `Ready` állapotú podokra küld forgalmat a `readinessProbe` alapján. Maga a podtörlés nem változtatja meg közvetlenül a HPA cél-replikaszámát, az csak akkor avatkozna közbe, ha a maradék podokon tartósan 50% fölé menne a CPU terhelés.

- Backend pod törlése: miközben a régi pod még `Terminating` állapotban volt, már elindult helyette egy új pod.
- Frontend pod törlése: 3 másodpercen belül felállt helyette az új pod `1/1 Running` státusszal.

## Helm

A teljes alkalmazás becsomagolva megtalálható a `./helm/two-tier-application` Helm chartban (`Chart.yaml`, `values.yaml` és a `templates/` alatti 8 sablon).

Chart ellenőrzése és renderelése:

```bash
helm lint ./helm/two-tier-application
helm template two-tier-app ./helm/two-tier-application --namespace lrm2f8
```

Telepítés és frissítés a projekt gyökerében lévő `deploy.sh` scripttel (Linuxon vagy Windows alatt Git Bashben), ami lefuttatja a lintet, a `helm upgrade --install` parancsot, majd kilistázza a futó erőforrásokat:

```bash
./deploy.sh
```

A release vizsgálata:

```bash
helm list -n lrm2f8
helm status two-tier-app -n lrm2f8
helm get values two-tier-app -n lrm2f8 --all
helm history two-tier-app -n lrm2f8
```

Konfiguráció frissítéséhez elég átírni a `values.yaml` fájlt (például a `loadGenerator.config.requestInterval` értékét `"1"`-ről `"5"`-re), majd újrafuttatni a `./deploy.sh` scriptet.

Release eltávolítása:

```bash
helm uninstall two-tier-app -n lrm2f8
```

A törlés minden Helm által létrehozott erőforrást eltávolít, csak az `lrm2f8` namespace marad meg. A `./deploy.sh` újrafuttatása tiszta `REVISION: 1` telepítést hoz létre.

## Test results

A tesztek képernyőképei és terminálkimenetei a beadott dokumentációban találhatók. A főbb mért eredmények:

- Terheléses tesztek: a 3 szinten a két backend pod CPU használata 44m/57m-ről 414m/423m-re, majd 500m/502m-re nőtt, a logok igazolták a kérések szétosztását.
- HPA: alacsony terhelésnél 2 pod (`1%/50%`), magas terhelésnél felskálázás 5 podra (`204%/50%`), terhelés leállítása után kb. 5 perces stabilizációval visszaskálázás 5 -> 4 -> 2 podra.
- Hibatűrés: törölt backend pod pótlása kb. 20 másodperc alatt, törölt frontend pod pótlása pár másodperc alatt.
- Rolling update: a `curl.exe http://localhost:8080` válasza átváltott `Kubernetes Two-Tier Web App (V2)` címre, a `curl.exe http://localhost:8080/api/message` kimenetében pedig megjelent a `VERSION 2.0` JSON válasz.
- Helm életciklus: `helm lint` 0 hibával futott, a `helm template` helyes erőforrásokat generált, `requestInterval: "5"` módosítás után frissült a load generator logjában az elvárt módon, majd tiszta `helm uninstall` és újratelepítés 1-es revízióval.