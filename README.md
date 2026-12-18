# Kubernetes házi feladat – Kétrétegű webalkalmazás

Kétrétegű webalkalmazás Kubernetesen: egy Nginx frontend továbbítja az API-hívásokat egy Python/Flask backendnek, egy külön load generator CPU-terhelést hajt a backendre, és egy Horizontal Pod Autoscaler (HPA) 2 és 5 replika között skálázza a backendet. Az egész egy Helm chartba van rakva.

- **Namespace:** yfs0b1
- **Docker image:** krurichard/python-homework:1.0 a backend és a load generator ugyanazt az image-et használja
- **Backend Service port:** 8080 (ClusterIP, a feladat „RandomPort-1" értéke)
- **Nginx NodePort:** 31324 (a feladat „RandomPort-2" értéke)



## 1. Az alkalmazás áttekintése

| Komponens |

| **Nginx frontend** | Kiszolgálja az index.html oldalt, és továbbítja az /api/ összes a és /health kéréseket a backend Service-nek. NodePort-on keresztül kívülről elérhető. 
| **Python backend** | APIk: /api/message, /api/info, /api/compute, /health. 2–5 replika HPA vezérli. ClusterIP.
| **Load generator** | Ugyanaz a Docker image, mint a backendé, de load-generator módban indítva. Párhuzamos /api/compute kéréseket küld a backend Service-nek, hogy CPU-terhelést generáljon.


## 2. Architektúra

 
          Böngésző / HTTP kliens
                   │  http://<NODE-IP>:31324
                   ▼
        ┌─────────────────────┐
        │   Nginx frontend     │  Deployment 1 replika
        │   NodePort Service   │  + ConfigMap (nginx.conf + index.html)
        └──────────┬──────────┘
                   │  http://python-backend:8080
                   ▼
        ┌─────────────────────┐        ┌──────────────────────────┐
        │   Python backend     │◄───────│  Python load generator    │
        │   Deployment (2–5)   │  /api/ │  Deployment (1 replika)    │
        │   ClusterIP Service  │ compute│  APP_MODE=load-generator   │
        │   + HPA (CPU 50%)    │        │  config ConfigMap-ből      │
        └─────────────────────┘        └──────────────────────────┘


Minden erőforrás a yfs0b1 namespace-ben fut. A load generator a Python Service-t hívja soha nem közvetlenül a Pod IP-ket, az Nginxtől függetlenül.


## 3. Docker image létrehozása

A backend és a load generator ugyanazt az image-et használja. Buildelés és feltöltés a Docker Hubra:

Létrehozásának lépései:

- docker build -t krurichard/python-homework:1.0
- docker login
- docker push krurichard/python-homework:1.0


A cluster a Docker Hubról publikus repóból húzza le az image-et. Az image-et a Helm chart values.yaml fájljában a python.image.repository és python.image.tag értékek határozzák meg.

A 8.2-es rolling update kísérlethez a demó során készül egy 2.0-s image is, miután az /api/message üzenetét megváltoztattuk.


## 4. Kubernetes telepítés


A javasolt telepítési mód a Helm, a deploy.sh scripten keresztül történik. A chart a következő erőforrásokat hozza létre a yfs0b1 namespace-ben:

- python-backend Deployment 2 replika + ClusterIP Service (8080)
- python-hpa HorizontalPodAutoscaler 2–5 replika, CPU 50%
- nginx-frontend Deployment 1 replika + NodePort Service (31324)
- nginx-config ConfigMap nginx.conf + index.html
- python-load-generator Deployment 1 replika
- load-generator-config ConfigMap


## 5. Terhelésgenerálás

A load generator APP_MODE=load-generator a load-generator-config ConfigMap-ből olvassa a:

Paraméter , Jelentés , Alapérték


- BACKEND_URL | A Python backend Service URL-je | http://python-backend:8080 
- REQUEST_INTERVAL | Várakozás a kérés-kötegek között (1 mp)
- COMPUTE_DURATION | Az /api/compute-nak átadott seconds (5)

Minden köteg CONCURRENT_REQUESTS darab párhuzamos kérést indít egy ThreadPoolExecutor-ral, naplózza az eredményt és a válaszoló backend pod hostnevét, majd alszik  REQUEST_INTERVAL másodpercet, és végtelen ciklusban ismétli.

Mivel a ConfigMap-ből jövő környezeti változók nem frissülnek egy már futó podban, a ConfigMap módosítása után újra kell indítani a load generatort egy restart paranccsal:

- kubectl rollout restart deployment/python-load-generator -n yfs0b1


## 6. Erőforrás-kezelés (requests és limits)


| Komponens | CPU request | CPU limit | Memória request | Memória limit |


| Python backend | 100m | 500m | 128Mi | 256Mi |
| Nginx frontend | 50m | 250m | 64Mi | 128Mi |
| Load generator | 50m | 200m | 64Mi | 128Mi |

Erőforrás-fogyasztás megtekintése:

- kubectl top pods -n yfs0b1
- kubectl top nodes
 

### A feladat elméleti kérdései

1. Mi a különbség a CPU request és a CPU limit között?
   A request az a garantált CPU-mennyiség, amit a scheduler lefoglal a podnak egy node-on. A limit a felső plafon, amennyit a konténer maximum használhat. A scheduling a request alapján dönt, nem a limit alapján.

2. Mi történik, ha egy konténer túllépi a memória-limitjét?
   A memória nem összenyomható, ezért a konténert a kernel kilövi, és a Deployment újraindítja.


3. Melyik komponens fogyasztja a legtöbb CPU-t magas terhelésnél?
   A Python backend, mert ő futtatja a prímszám-számítást. A load generator nagyrészt a HTTP-válaszokra vár, alig terheli a CPU-t.


## 7. Hibatűrés és helyreállítás

Backend helyreállítása és törlése:

- kubectl get pods -n yfs0b1
- kubectl delete pod <python-backend-pod-neve> -n yfs0b1
- kubectl get pods -n yfs0b1  

A Kubernetes új podot hoz létre helyette

Nginx törlés és helyreállítása:

kubectl delete pod <nginx-frontend-pod-neve> -n yfs0b1
   

### A feladat elméleti kérdései (7.3)

- Mi a Deployment szerepe?
A Deployment leírja a kívánt állapotot milyen image, hány replika, és kezeli a frissítéseket rolling update. ReplicaSet-eken keresztül tartja fenn a megadott replikaszámot.

- Mi a ReplicaSet szerepe?
A ReplicaSet gondoskodik arról, hogy mindig a megadott számú pod fusson. Ha egy pod megszűnik, újat hoz létre helyette.

- Mi a Service szerepe?
A Service stabil hálózati végpontot nevet és IP-t ad a podokhoz, és elosztja a forgalmat a healthy podok között. A podok változhatnak de a Service neve és címe változatlan marad.

- Miért nem törik el véglegesen az alkalmazás egy pod törlésekor?
Mert a ReplicaSet azonnal létrehoz egy pótpodot, a Service pedig a megmaradt vagy új healthy podokra irányít, így a szolgáltatás elérhető marad.

- Mi történik a HPA replikaszámával, ha egy Python podot törlünk? 
A HPA kívánt replikaszáma önmagában nem változik a törléstől, a ReplicaSet egyszerűen helyreállítja azt a darabszámot, amit a HPA éppen megkíván.


## 8. Konfiguráció- és alkalmazásfrissítés

8.1 – Nginx konfiguráció/HTML frissítése.
Módosítjuk az nginx-config ConfigMap-et nginx-configmap.yaml, helm upgrade -del alkalmazzuk, majd:

- kubectl rollout restart deployment/nginx-frontend -n yfs0b1
 

8.2 – Python alkalmazás frissítése (rolling update, 1.0 → 2.0). 
Megváltoztatjuk az /api/message üzenetét, buildelünk és pusholunk egy 2.0 -s image-et, majd:

- docker build -t krurichard/python-homework:2.0 .
- docker push krurichard/python-homework:2.0
- helm upgrade --install yfs0b1 ./helm/webapp -n yfs0b1 --set python.image.tag=2.0
 

Kubernetes simán rolling update-el cseréli le a podokat, leállás nélkül.

8.3 – Load generator konfiguráció frissítése. 
Módosítjuk a load-generator-config ConfigMap egy paraméterét, helm upgrade , majd rollout restart a load generatoron, és megfigyeljük a CPU-ra és a HPA-ra gyakorolt hatást.


## 9. Helm


- helm lint ./helm/webapp
- helm template yfs0b1 ./helm/webapp --namespace yfs0b1
- ./deploy.sh        # telepítés vagy frissítés
- helm list -n yfs0b1
- helm status yfs0b1 -n yfs0b1
- helm get values yfs0b1 -n yfs0b1

 Frissítés egy érték módosítása után:
- ./deploy.sh

 Eltávolítás:
- helm uninstall yfs0b1 -n yfs0b1


A helm uninstall eltávolítja az összes chart által kezelt erőforrást ami többek között a Deployment-ek, Service-ek, HPA, ConfigMap-ek. A namespace megmarad, ezért a ./deploy.sh újra futtatásával újra telepíthető.


## 10. Teszteredmények

Az alábbi demókat egy lokális Docker Desktop Kubernetes clusteren futtattam. A tanszéki közös clusteren a CPU-requests 99% körül állt, ezért ott a podok Pending állapotban ragadtak amikor megpróbáltam törölni és újraindítani egy podot a feladat során. Ezért inkább a saját klaszteren csináltam újra a feladatsort.

A feladat 10.2 szerint kötelezően bemutatandó elemek:


| 1 | Működő Nginx frontend (HTML oldal) 
| 2 | Kommunikáció a backenddel /api/message , /api/compute 
| 3 | Két vagy több különböző backend hostname  /api/info 
| 4 | CPU-fogyasztás terhelés alatt kubectl top pods 
| 5 | HPA felskálázás 2 → 5 
| 6 | HPA visszaskálázás 5 → 2 
| 7 | Sikeres Helm telepítés és frissítés

### 10.1-10.2 – Nginx frontend és backend-kommunikáció

A frontendet port-forwarddal értem el localhost:31324 közvetlenül nem jött össze a Docker Desktop WSL2 hálózatán, ezért port-forward a Service-re és innentől ezt használtam:

- kubectl port-forward -n yfs0b1 service/nginx-frontend 8000:80 

Az Nginx által kiszolgált HTML oldal betöltődik a böngészőben, és a rajta lévő gombok a backendet hívják az Nginx reverse proxyn keresztül:


# HTML oldal
- curl http://localhost:8000/

![Frontend localhost](screenshots/frontend_html.png)

# backend üzenet az Nginxen át

- curl http://localhost:8000/api/message

![api/message](screenshots/api_message.png)


### 10.3 – Több különböző backend hostname (load balancing)

Az /api/info ismételt hívása különböző backend podok hostnevét adja vissza, ami igazolja, hogy a Service elosztja a kéréseket a replikák között:


- curl http://localhost:8000/api/info

![api/info](screenshots/api_info.png)


Két különböző hostname ( ...-lkrbg és ...-s9vvm ) a terheléselosztás működik.


### 10.4 – CPU-intenzív számítás /api/compute 


- curl "http://localhost:8000/api/compute?seconds=5"

![api/compute](screenshots/api_compute.png)


### 10.5-10.8 – HPA felskálázás terhelés alatt 2 → 5

A terhelést a load-generator ConfigMap paramétereinek növelésével fokoztam, majd újraindítottam a load generatort:

- kubectl patch configmap load-generator-config -n yfs0b1 --type merge
- kubectl rollout restart deployment/python-load-generator -n yfs0b1
   

A backend CPU-ja terhelés alatt a limithez közel:


- kubectl top pods -n yfs0b1

![top pods](screenshots/helm_5_replica_2_cpuusage.png)

A HPA a cél 50% sokszorosát mérte, és felskálázott a maximum 5 replikára:

- kubectl get hpa -n yfs0b1

- kubectl get pods -n yfs0b1

![cpu terheltség](screenshots/helm_5_replica_1.png)


### 10.9 – HPA leskálázás 5 → 2

A terhelés megszüntetése után a load generator leállítása a HPA a minReplicas értékre, 2-re skálázott vissza a scale-down a stabilizációs ablak miatt pár perc késleltetéssel történik:


- kubectl get hpa -n yfs0b1

![vissza 2-re](screenshots/replica_scale_down.png)


### 10.10-10.11 – Hibatűrés pod helyreállítás

Backend pod törlése után a ReplicaSet azonnal új podot hoz létre, és a Service továbbra is válaszol:

- kubectl delete pod <python-backend-pod> -n yfs0b1
- kubectl get pods -n yfs0b1      # új pod jelenik meg később

![backend](screenshots/backendpod_delete.png)

Ugyanez az Nginx frontend podra is: törlés után új pod jön létre, és az oldal ismét elérhető.

![frontend törlés](screenshots/frontendpod_delete1.png)

![frontend létrejön megint](screenshots/frontendpod_delete2.png)


### 10.12-10.13 – Konfiguráció- és alkalmazásfrissítés

ConfigMap frissítés: az nginx-config ConfigMap HTML-jének módosítása és rollout restart után az oldalon megjelent a módosított tartalom (valami hasonló hogy „Updated 1 times").

![parancs](screenshots/configmap_update1.png)

![változás](screenshots/configmap_update2.png)

Rolling update 1.0 → 2.0 az /api/message üzenetének megváltoztatása, 2.0 -s image buildelése és feltöltése:


- kubectl set image deployment/python-backend python-backend=krurichard/python-homework:2.0 -n yfs0b1
- kubectl rollout status deployment/python-backend -n yfs0b1
- curl http://localhost:8000/api/message
  
Az image-frissítést kubectl set image el végeztem helm upgrade helyett, mert a HPA és a helm upgrade valami probléma volt amit nem tudtam megcsinálni de a csere így is sikeresen végződött.

![docker build](screenshots/python_image2_1.png)

![docker push](screenshots/python_image2_2.png)

![image update](screenshots/python_image2_3.png)

![dockerben is](screenshots/python_image2_4.png)


### 10.14-10.16 – Helm telepítés és frissítés

A release telepítése és frissítése és törlése :

- helm upgrade --install yfs0b1 ./helm/webapp -n yfs0b1 --create-namespace

- helm upgrade --install yfs0b1 ./helm/webapp -n yfs0b1

STATUS: deployed, REVISION: 2

![törlés](screenshots/helm_uninstall.png)

![upgrade](screenshots/helm_uninstall2.png)

![kimenete](screenshots/helm_uninstall3.png)

![kimenet1](screenshots/helm_uninstall4.png)


### 10.9 – Végső ellenőrzés


- kubectl get all -n yfs0b1

5 db python-backend pod Running + HPA, deployment-ek, service-ek, HPA
   

![kimenet](screenshots/helm_deployed12.png)



### Repó szerkezete

   
kubernetes-homework/
├── python-app/        app.py, Dockerfile, requirements.txt
├── nginx/             index.html, nginx.conf
├── helm/webapp/       Chart.yaml, values.yaml, templates/, README.md
├── deploy.sh
└── README.md

