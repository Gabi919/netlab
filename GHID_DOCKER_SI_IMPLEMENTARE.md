# NetLab — ghid Docker și etape de implementare

Actualizat: 8 decembrie 2026.

Repository: [Gabi919/netlab](https://github.com/Gabi919/netlab).

Acest ghid reunește pașii discutați pentru pregătirea mediului, crearea laboratorului Docker și implementarea aplicației. Este destinat persoanei care preia dezvoltarea. Specificația completă, contractele și criteriile de acceptare se găsesc în [docs.md](docs.md).

**Stadiu:** infrastructura Docker este implementată și verificată pe Windows cu Ubuntu WSL2. Ghidul de pornire este în [README.md](README.md). Validarea configurației este disponibilă în terminal, iar API-ul local oferă control, diagnosticare, metrici și alerte. Interfața React și integrarea completă rămân de implementat.

## 1. Scopul și limitele primei versiuni

NetLab este un laborator web local pentru înțelegerea rutării, diagnosticarea conectivității și observarea traficului între containere Linux. Testele trebuie să genereze trafic real.

MVP-ul include o topologie fixă, pornire/oprire/resetare, afișarea configurației IPv4, Ping, Traceroute, grafice RX/TX și alerte în interfață.

Decizii pentru a păstra implementarea simplă:

- Un singur utilizator, un singur laborator activ și un singur proces backend.
- Configurație în JSON și Compose; fără bază de date și fără autentificare.
- Istoricul testelor, metricilor și alertelor rămâne în memorie.
- Interfață în română; propunerea simplificată este o singură pagină cu topologia, detaliile nodului selectat, diagnosticare și monitorizare.
- Cele cinci module din specificație sunt responsabilități logice în cod, nu cinci servicii separate.
- Editarea dinamică a topologiei, conturile, accesul la distanță, rapoartele și protocoalele avansate sunt dezvoltări ulterioare.

## 2. Stadiul verificat la 8 decembrie 2026

| Componentă sau verificare | Rezultat observat |
| --- | --- |
| WSL | Actualizarea la `3.0.5.0` s-a încheiat cu succes |
| Ubuntu | Rulează în modul WSL2 |
| Docker Desktop | `4.102.0` |
| Docker Engine și CLI | `29.10.1`, Linux/amd64 |
| Docker Compose | `v5.8.1` |
| Backend Docker Desktop | WSL2 |
| Integrare WSL | Activată pentru distribuția implicită și explicit pentru Ubuntu; modificările au fost aplicate |
| Acces din Ubuntu | `docker version` afișează Client și Server; Compose răspunde |
| Container demonstrativ | `docker run --rm hello-world` a afișat `Hello from Docker!` |
| Socket Docker în Ubuntu | `/var/run/docker.sock` este disponibil |
| Git înainte de adăugarea acestui ghid | Branch `main`, sincronizat cu `origin/main`, fără modificări locale |

Acestea sunt versiuni observate pe calculatorul de dezvoltare, nu o cerință de a instala exact aceleași versiuni pe orice calculator. Pe un alt sistem se repetă verificările și se înregistrează versiunile folosite.

Versiunea aplicației WSL, de exemplu `3.0.5.0`, și coloana `VERSION 2` a distribuției Ubuntu descriu lucruri diferite. Pentru Docker folosim distribuția în modul WSL2.

Verificarea infrastructurii a confirmat rutarea prin R1, probele Ping și Traceroute, răspunsul HTTP `200` și recuperarea după repornire. Scenariile complete de acceptare pentru MVP rămân descrise în secțiunea 11.

## 3. Arhitectura și tech stack-ul

```text
Browser Windows
       |
       v
React + TypeScript + Vite
       | /api, prin proxy local
       v
FastAPI + Pydantic, în Ubuntu WSL2
       |
       v
Docker SDK / Docker Compose
       |
       v
Docker Engine din Docker Desktop
       |
       v
Containerele PC1, PC2, R1 și SRV1
```

Backendul execută testele în containerul sursă prin Docker exec. Browserul nu primește acces la Docker. Accesul direct din Windows la IP-urile containerelor nu este o condiție a soluției.

| Etapă | Tech stack | Rezultat urmărit |
| --- | --- | --- |
| 1. Infrastructură | Windows, WSL2/Ubuntu, Docker Desktop, Docker Compose, Alpine, Nginx, shell | Laborator funcțional cu rutare prin R1 |
| 2. Configurare și validare | JSON, Python, Pydantic, modulul standard `ipaddress` | Manifest validat și concordant cu Compose |
| 3. Backend și diagnosticare | Python, FastAPI, Uvicorn, Docker SDK pentru Python, Ping, Traceroute | Controlul laboratorului prin API |
| 4. Interfață | React, TypeScript, Vite, React Flow | Topologie vizuală și acțiuni din browser |
| 5. Monitorizare și alerte | Docker Stats API, Python, Chart.js, polling | Metrici reale și alerte locale |
| 6. Integrare și documentare | pytest, HTTPX, shell, Markdown | Testele obligatorii și instrucțiuni reproductibile |

Porturi propuse: interfața la `127.0.0.1:5173`, backendul la `127.0.0.1:8000`. Vite va redirecționa `/api` către backend. Accesul din browserul Windows prin localhost se verifică în etapa de integrare.

## 4. Instalarea și configurarea mediului

### 4.1. Cerințe de bază

Sunt necesare virtualizarea hardware activată, Windows compatibil cu versiunea Docker Desktop instalată, WSL2 și Ubuntu. Cerințele oficiale Docker pentru sistemul ales prevalează.

Buget orientativ pentru NetLab: 4 nuclee, 8 GB RAM și 10 GB liberi; recomandat 6–8 nuclee, 16 GB RAM și 20 GB liberi. Aceste valori sunt estimări de proiect.

### 4.2. Comenzi în CMD sau PowerShell, pe Windows

Verificarea și actualizarea WSL:

```cmd
wsl --update
wsl --version
wsl --list --verbose
```

Dacă Ubuntu nu este instalat, se execută într-un terminal Windows cu drepturile necesare:

```cmd
wsl --install -d Ubuntu
```

La prima pornire a Ubuntu se creează utilizatorul Linux. Se respectă eventualele cereri de repornire Windows.

Dacă Ubuntu există, dar apare cu `VERSION 1`, se convertește:

```cmd
wsl --set-version Ubuntu 2
```

Pe calculatorul deja pregătit, instalarea și conversia nu mai sunt necesare.

### 4.3. Setările Docker Desktop

Se instalează și se pornește [Docker Desktop pentru Windows](https://docs.docker.com/desktop/setup/install/windows-install/).

La instalare, configurația aleasă pentru acest proiect este:

- `Per-user installation`.
- Backend `WSL 2`.
- `Allow Windows Containers` debifat; laboratorul folosește containere Linux.
- Scurtătura pe desktop este opțională.

În aplicație se verifică backendul WSL2 și se activează integrarea cu Ubuntu. Etichetele diferă între interfețele Docker Desktop:

| Setare | Interfața clasică | Interfața observată pe calculatorul de dezvoltare |
| --- | --- | --- |
| Backend WSL2 | Settings → General → Use WSL 2 based engine, dacă opțiunea este afișată | Settings → VM resources afișează `WSL2 backend` |
| Integrare Ubuntu | Settings → Resources → WSL Integration → Ubuntu | Settings → WSL integration → distribuția implicită activată și Ubuntu selectat |
| Aplicare | Apply / Apply & Restart | Apply & Restart Engine |

Aplicarea acestor modificări poate reporni motorul și afecta containerele care rulează. Pe calculatorul de dezvoltare modificările au fost aplicate și motorul a revenit în starea `Engine running`.

Se păstrează backendul WSL2 cu integrarea completă, deoarece backendul Python va avea nevoie de acces la API-ul motorului Docker din Ubuntu.

Docker Desktop include Engine, CLI și Compose. Nu se instalează un al doilea Docker Engine în Ubuntu cu `apt install docker.io` sau `docker-ce`. Kubernetes și extensiile Docker nu sunt necesare pentru acest MVP.

### 4.4. Accesul la proiect din CMD și Ubuntu

Din CMD se intră în Ubuntu:

```cmd
wsl -d Ubuntu
```

În Ubuntu, pe calculatorul de dezvoltare:

```bash
cd /home/gabi/netlab-app
ls -la
git status
```

Pentru alt colaborator, pe o instalare nouă, repository-ul poate fi clonat în directorul personal Ubuntu:

```bash
cd ~
git clone https://github.com/Gabi919/netlab.git netlab-app
cd netlab-app
```

Se folosește o singură variantă: deschiderea directorului existent sau clonarea pe un sistem nou. Pentru un repository privat, colaboratorul se autentifică în GitHub cu propriul cont autorizat.

Opțional, dacă VS Code și integrarea sa WSL sunt disponibile:

```bash
code .
```

Proiectul rămâne în sistemul de fișiere Linux. În VS Code se verifică indicatorul `WSL: Ubuntu`, iar comenzile de proiect se rulează în terminalul Ubuntu.

### 4.5. Pachetele necesare în Ubuntu pentru prima etapă

```bash
sudo apt update
sudo apt install -y git curl ca-certificates iproute2
```

| Pachet | Utilizare pe gazda Ubuntu |
| --- | --- |
| `git` | Versionarea proiectului |
| `curl` | Cereri HTTP și verificări |
| `ca-certificates` | Verificarea certificatelor HTTPS |
| `iproute2` | Inspectarea adreselor și rutelor cu `ip` |

`sudo` cere parola utilizatorului Ubuntu; caracterele tastate nu sunt afișate.

În etapa Docker nu sunt necesare biblioteci Python sau npm. Uneltele de rețea ale dispozitivelor virtuale se instalează în imaginile lor, separat de pachetele gazdei Ubuntu.

### 4.6. Verificarea Docker din Ubuntu

Cu Docker Desktop pornit:

```bash
docker version
docker compose version
docker run --rm hello-world
```

Acceptare: prima comandă afișează Client și Server, Compose afișează versiunea, iar ultima comandă afișează `Hello from Docker!`. Aceste verificări au reușit deja pe calculatorul de dezvoltare.

### 4.7. Verificarea rețelelor existente

```bash
ip -4 address
ip -4 route
docker network ls
docker network inspect bridge
```

Se inspectează și celelalte rețele Docker, dacă există, împreună cu rutele Windows și VPN. În CMD/PowerShell se pot consulta:

```cmd
ipconfig
route print -4
```

În rezultatele furnizate pentru calculatorul de dezvoltare apar rețeaua WSL `192.168.208.0/20` și bridge-ul Docker `172.17.0.0/16`. Acestea nu se suprapun cu LAN-urile propuse `192.168.10.0/24` și `192.168.20.0/24`. Rezultatele respective nu constituie o verificare completă a rețelelor Windows/VPN.

Dacă o subrețea propusă se suprapune cu o rețea existentă, se schimbă coerent adresarea din Compose, manifest, gateway-uri, scripturi și comenzi de test.

## 5. Etapa 1 — construirea laboratorului Docker

Următoarele șapte subetape descriu infrastructura implementată și pașii pentru a o verifica pe alt calculator.

### 5.1. Crearea imaginilor

Clienții și routerul folosesc aceeași imagine Docker.

```text
netlab-app/
  docs.md
  GHID_DOCKER_SI_IMPLEMENTARE.md
  .gitignore
  infrastructure/
    compose.yaml
    topology.json
    endpoint-route.sh
    network/
      Dockerfile
    server/
      Dockerfile
      index.html
  tests/
    infrastructure.sh
  README.md
```

| Imagine | Dispozitive | Comportament |
| --- | --- | --- |
| Alpine cu unelte de rețea | PC1, PC2, R1 | Containere care rămân pornite; executarea probelor și, pentru R1, rutare Linux |
| Nginx bazat pe Alpine, extins cu unelte | SRV1 | Serviciu HTTP pe portul 80 și diagnosticare |

În Dockerfile-urile bazate pe Alpine se includ:

```dockerfile
RUN apk add --no-cache \
    iproute2 \
    iputils-ping \
    traceroute \
    curl \
    ca-certificates
```

Fragmentul este o instrucțiune Dockerfile, nu o comandă de executat în terminalul Ubuntu. În imaginea serverului, Nginx este deja furnizat de imaginea oficială de bază.

| Pachet în container | Rol |
| --- | --- |
| `iproute2` | Citirea și configurarea adreselor și rutelor |
| `iputils-ping` | Probe ICMP cu `ping` |
| `traceroute` | Determinarea hop-urilor până la destinație |
| `curl` | Testarea HTTP din PC1 |
| `ca-certificates` | Suport pentru verificarea certificatelor HTTPS |

Pentru `traceroute`, depozitul Alpine `community` al aceleiași versiuni trebuie să fie activ. Nu se amestecă pachete din ramuri Alpine diferite. Versiunile folosite la verificare sunt `alpine:3.24.4` și `nginx:1.30.8-alpine3.24`.

Dockerfile-urile copiază scripturile și le fac executabile. Scripturile shell folosesc terminatoare de linie LF. Se preferă contexte de build limitate la infrastructură; `token.txt` și alte secrete nu intră în imagini. Dacă se folosește rădăcina repository-ului drept context, se adaugă și reguli `.dockerignore` corespunzătoare.

**Acceptare:** imaginile se construiesc, iar comenzile `ip`, `ping`, `traceroute` și `curl` sunt disponibile în containerele care le utilizează.

### 5.2. Scripturile de inițializare și rutele endpointurilor

`infrastructure/endpoint-route.sh` configurează rutele lui PC1, PC2 și SRV1 înainte de pornirea proceselor principale. Compose furnizează adresa și gateway-ul fiecărui endpoint. În modul `--router`, scriptul elimină ruta IPv4 implicită instalată de Docker.

Pe PC1 și PC2, configurația urmărită este:

```bash
ip route replace default via 192.168.10.254
```

Pe SRV1:

```bash
ip route replace default via 192.168.20.254
```

Dockerfile-ul serverului copiază același script în `/docker-entrypoint.d/20-netlab-network.sh`. Nginx îl rulează înainte de pornirea serviciului. [Inițializarea imaginii oficiale Nginx](https://github.com/nginx/docker-nginx/blob/master/entrypoint/docker-entrypoint.sh)

Reguli pentru scripturi:

- Configurația se aplică la fiecare pornire, inclusiv după stop/start.
- `ip route replace` permite reaplicarea configurației.
- Interfețele se identifică după adrese/subrețele; nu se presupune ordinea `eth0`/`eth1`.
- Se verifică existența interfeței și a adresei așteptate; erorile de configurare apar în loguri.
- Procesul principal este pornit astfel încât semnalele de oprire să ajungă corect la el, de exemplu prin `exec` în scriptul de intrare.
- Nu se instalează pachete la pornirea containerelor. Imaginile sunt pregătite anterior.

**Acceptare:** după repornirea unui endpoint, gateway-ul prin R1 reapare automat.

### 5.3. Serviciile, rețelele și adresarea în Compose

Topologia fixă:

```text
PC1 ──┐
      SW1 ── R1 ── SW2 ── SRV1
PC2 ──┘
```

SW1 și SW2 sunt rețele Docker bridge, nu containere de switch.

| Element | LAN A — `192.168.10.0/24` | LAN B — `192.168.20.0/24` | Rutare |
| --- | --- | --- | --- |
| SW1 / `netlab_lan_a` | Rezervare IPAM `192.168.10.1` | — | Bridge Docker |
| SW2 / `netlab_lan_b` | — | Rezervare IPAM `192.168.20.1` | Bridge Docker |
| `pc1` | `192.168.10.10/24` | — | Implicit via `192.168.10.254` |
| `pc2` | `192.168.10.20/24` | — | Implicit via `192.168.10.254` |
| `r1` | `192.168.10.254/24` | `192.168.20.254/24` | Rețele direct conectate; forwarding activ |
| `srv1` | — | `192.168.20.10/24` | Implicit via `192.168.20.254` |

Masca pentru `/24` este `255.255.255.0`.

`compose.yaml` declară următoarea configurație.

- Proiectul `netlab`, folosit consecvent și în comenzi.
- Serviciile `pc1`, `pc2`, `r1`, `srv1`.
- Două rețele `bridge`, cu numele `netlab_lan_a` și `netlab_lan_b`.
- Pe ambele bridge-uri, `inhibit_ipv4: "true"` oprește atribuirea adresei IPv4 către bridge, iar `enable_ip_masquerade: "false"` dezactivează NAT-ul Docker. IPv6 este dezactivat pe aceste rețele.
- IPAM cu subrețelele, adresele `.1` rezervate și IP-urile fixe ale serviciilor.
- PC1 și PC2 conectate numai la LAN A, SRV1 numai la LAN B, R1 la ambele.
- Fără o rețea implicită suplimentară comună care să ocolească R1.
- Fără publicarea portului HTTP al SRV1 către gazdă.
- Parametrii scripturilor, procesele principale și capabilitățile necesare.

Adresele `.1` sunt rezervate de IPAM. Endpointurile folosesc `.254` ca gateway, iar R1 are doar rutele către cele două LAN-uri. DNS-ul configurat pentru containere folosește loopback.

Pe Docker Engine `29.10.1`, varianta inițială cu `internal: true` a permis traficul în fiecare LAN și a blocat testele dintre LAN-uri, chiar cu forwarding activ în R1. Implementarea folosește opțiunile bridge descrise mai sus pentru a păstra rutarea în laborator. [Opțiunile driverului bridge](https://docs.docker.com/engine/network/drivers/bridge/)

`topology.json` descrie cele șase noduri, cele cinci legături, rolurile, interfețele și subrețelele. În etapa 2 se validează concordanța lui cu Compose.

**Acceptare:** sunt create patru containere și două bridge-uri ale proiectului, cu IP-urile așteptate.

### 5.4. Forwarding și permisiuni

Serviciul R1 include în Compose:

```yaml
sysctls:
  net.ipv4.ip_forward: "1"
```

Routerul poate astfel retransmite pachete între LAN-uri. Rutele către ambele subrețele sunt direct conectate, deci nu sunt necesare rute statice suplimentare pe R1 sau NAT între LAN-uri.

`NET_ADMIN` se acordă containerelor care își configurează rutele; `NET_RAW` se păstrează sau se acordă acolo unde îl necesită probele. Nu se folosește `privileged: true`. Activarea forwarding-ului este limitată la R1, fără modificări generale în Windows.

După pornire, verificarea din R1 se face din Ubuntu astfel:

```bash
docker compose -p netlab exec -T r1 cat /proc/sys/net/ipv4/ip_forward
```

Comanda presupune că terminalul este în directorul `infrastructure`. Rezultatul așteptat este `1`.

### 5.5. Construirea și pornirea laboratorului

Din rădăcina repository-ului, după instalarea dependențelor Python din README, se poate porni laboratorul cu următoarele comenzi.

```bash
.venv/bin/python -m backend.configure start --build
cd infrastructure
docker compose -p netlab ps
```

Pe alt calculator se adaptează doar calea repository-ului. Toate comenzile Compose din continuare se execută din acest director.

`start` validează manifestul și îl compară cu configurația rezolvată prin `docker compose config`. Apoi pornește laboratorul în fundal. Opțiunea `--build` construiește în prealabil imaginile.

Investigarea erorilor:

```bash
docker compose -p netlab logs --tail=100
```

Verificarea configurației efective:

```bash
docker compose -p netlab exec -T pc1 ip -4 address
docker compose -p netlab exec -T pc1 ip -4 route
docker compose -p netlab exec -T pc2 ip -4 route
docker compose -p netlab exec -T srv1 ip -4 route
docker compose -p netlab exec -T r1 ip -4 address
docker compose -p netlab exec -T r1 ip -4 route
docker compose -p netlab exec -T r1 cat /proc/sys/net/ipv4/ip_forward
docker network inspect netlab_lan_a netlab_lan_b
```

**Acceptare:** toate cele patru servicii rămân pornite, IP-urile și rutele sunt corecte, iar forwarding-ul R1 este `1`.

### 5.6. Ping, Traceroute și HTTP

În LAN A, PC1 către PC2:

```bash
docker compose -p netlab exec -T pc1 ping -c 4 -W 1 -w 8 192.168.10.20
```

Între LAN-uri, PC1 către SRV1:

```bash
docker compose -p netlab exec -T pc1 ping -c 4 -W 1 -w 8 192.168.20.10
```

Traseul către server:

```bash
docker compose -p netlab exec -T pc1 traceroute -n -q 1 -w 1 -m 8 192.168.20.10
```

Test HTTP:

```bash
docker compose -p netlab exec -T pc1 curl -i --max-time 5 http://192.168.20.10
```

| Test | Rezultat de acceptare |
| --- | --- |
| Ping PC1 → PC2 | 4 răspunsuri din 4, pierderi 0% după stabilizare |
| Ping PC1 → SRV1 | 4 răspunsuri din 4, pierderi 0% după stabilizare |
| Traceroute PC1 → SRV1 | R1, `192.168.10.254`, apare la primul hop |
| HTTP PC1 → SRV1 | Status `200` și pagina demonstrativă |

Dacă rutarea nu funcționează, se investighează gateway-urile endpointurilor, rutele de retur, forwarding-ul și izolarea rețelelor înainte de construirea interfeței.

### 5.7. Întreruperea și recuperarea

Oprirea routerului:

```bash
docker compose -p netlab stop r1
```

Se repetă cele două comenzi Ping. Rezultatul obligatoriu: PC1 → SRV1 eșuează, PC1 → PC2 funcționează.

Pornirea routerului:

```bash
docker compose -p netlab start r1
```

După inițializare se repetă Ping, Traceroute și HTTP către SRV1. Conectivitatea trebuie să revină fără intervenție manuală asupra rutelor.

Repornirea unui endpoint și a întregului laborator:

```bash
docker compose -p netlab stop pc1
docker compose -p netlab start pc1
docker compose -p netlab exec -T pc1 ip -4 route

docker compose -p netlab stop
docker compose -p netlab start
docker compose -p netlab ps
```

După stabilizare se repetă testele de conectivitate. Oprirea păstrează containerele și rețelele. Resetarea viitoare a aplicației va recrea numai resursele NetLab, nu resursele altor proiecte.

Din rădăcina proiectului, `bash tests/infrastructure.sh` verifică rutele și forwarding-ul, execută probele și testează recuperarea cu timpi limitați. Scriptul încearcă să repornească serviciile oprite de test dacă o verificare eșuează. Rezultatele verificate sunt în [README.md](README.md).

## 6. Probleme frecvente la pregătire și infrastructură

| Simptom | Ce se verifică |
| --- | --- |
| `docker` nu este disponibil în Ubuntu | Docker Desktop pornit, backend WSL2, integrarea distribuției Ubuntu aplicată; se redeschide terminalul Ubuntu |
| CLI afișează Client, dar nu ajunge la Server | Starea motorului Desktop, integrarea WSL și contextul Docker; nu se instalează imediat încă un motor |
| `hello-world` nu se descarcă | Accesul la registry, DNS, proxy/VPN și starea Docker; laboratorul încă nu poate fi considerat pregătit |
| Alpine nu găsește `traceroute` | Depozitul `community` activ pentru aceeași versiune Alpine |
| Scriptul nu poate fi executat | Permisiunile de execuție, calea copiată în imagine și terminatoarele LF |
| `Operation not permitted` la schimbarea rutelor | Capabilitatea `NET_ADMIN` pe serviciul care configurează ruta |
| PC1 ajunge la PC2, dar nu la SRV1 | Gateway PC1, ruta de retur SRV1, ambele interfețe R1 și `ip_forward=1` |
| SRV1 rămâne accesibil cu R1 oprit | Rețele comune suplimentare, rute sau gateway-uri care ocolesc routerul |
| Funcționează doar până la primul restart | Reaplicarea configurației în scriptul de intrare |

## 7. Etapa 2 — configurare și validare

**Stack:** Python, Pydantic, JSON și modulul standard `ipaddress`.

Modulul `backend/modules/topology.py` încarcă `infrastructure/topology.json` și validează nodurile, interfețele, legăturile și subrețelele. Modulul `backend/modules/configuration.py` compară manifestul cu Compose și citește configurația IPv4 din containere.

Validările includ:

- ID-uri unice și roluri permise: `pc1`, `pc2`, `r1`, `srv1`, `sw1`, `sw2`.
- IP-uri și prefixe IPv4 valide; adresele aparțin subrețelelor declarate.
- Lipsa duplicatelor, a suprapunerilor și a utilizării adreselor rezervate pentru rețea/broadcast sau gateway bridge.
- Gateway-uri în subrețeaua endpointului și corespondența lor cu interfețele R1.
- Legături către noduri existente și conectarea dispozitivelor la LAN-urile așteptate.
- Concordanță între manifest, serviciile Compose, IPAM și IP-urile serviciilor.
- Compararea configurației așteptate cu configurația observată în containere.

`python -m backend.configure validate` verifică manifestul și Compose. `python -m backend.configure start` aplică verificările înainte de crearea sau pornirea containerelor. `python -m backend.configure inspect` compară adresele, prefixele, rutele și forwarding-ul IPv4 cu ceea ce rulează în Docker. Comenzile și instalarea dependențelor sunt descrise în [README.md](README.md).

**Acceptare:** manifestul valid este acceptat, iar cazurile cu IP duplicat sau adresă în afara subrețelei sunt respinse; configurația se reface la repornire.

## 8. Etapa 3 — backend și diagnosticare

**Stack:** Python, FastAPI, Uvicorn, Pydantic și Docker SDK pentru Python. Versiunile sunt în `backend/requirements.txt`. Testele API folosesc `unittest` și HTTPX din `backend/requirements-dev.txt`.

Pornirea pe `127.0.0.1:8000` și exemplele de utilizare sunt în [README.md](README.md). Starea de accesibilitate pentru PC2, R1 și SRV1 se actualizează prin colectorul din etapa 5.

Structura propusă:

```text
backend/
  main.py
  requirements.txt
  modules/
    topology.py
    virtualization.py
    configuration.py
    diagnostics.py
    monitoring.py
```

Responsabilități:

- FastAPI expune REST sub `/api/v1` și validează cererile cu Pydantic.
- Compose, apelat cu proiectul și calea prestabilite, gestionează crearea și operațiunile globale.
- SDK-ul gestionează starea, start/stop individual, exec și stats.
- Accesul la Docker se verifică inclusiv prin SDK; disponibilitatea CLI-ului singură nu dovedește conectarea SDK-ului.
- Operațiunile de modificare se serializează; acțiunile concurente incompatibile sunt respinse.
- Comenzile de diagnosticare sunt prestabilite și primesc argumente separate; clientul nu trimite shell liber, ID-uri Docker arbitrare sau IP-uri externe.

| Metodă | Rută completă | Rol |
| --- | --- | --- |
| GET | `/api/v1/health` | Backend și Docker disponibile |
| GET | `/api/v1/topology` | Noduri, legături și subrețele |
| GET | `/api/v1/devices` | Stare container/rețea și accesibilitate |
| GET | `/api/v1/devices/{id}/config` | IP-uri, gateway-uri și rute așteptate/observate |
| POST | `/api/v1/lab/start` | Validare, creare și pornire laborator |
| POST | `/api/v1/lab/stop` | Oprirea containerelor NetLab |
| POST | `/api/v1/lab/reset` | Recrearea NetLab și golirea istoricului temporar |
| POST | `/api/v1/devices/{id}/start` | Pornirea dispozitivului |
| POST | `/api/v1/devices/{id}/stop` | Oprirea dispozitivului |
| POST | `/api/v1/diagnostics/ping` | Ping real din containerul sursă |
| POST | `/api/v1/diagnostics/traceroute` | Traceroute real din containerul sursă |
| GET | `/api/v1/monitoring` | Contoare și rate RX/TX pe interfață, maximum 60 de eșantioane per container |
| GET | `/api/v1/alerts` | Alerte active și maximum 100 de evenimente recente |

Acțiunile sunt sincrone: termen de 60 s pentru laborator și 10 s pentru un dispozitiv, cu imaginile construite anterior. Un timeout nu garantează anularea operației Docker; se recitește starea înainte de următoarea modificare. Nu se returnează `202` fără urmărirea operației.

Erori comune: `404` pentru ID necunoscut, `409` pentru sursă oprită sau operațiune incompatibilă, `422` pentru parametri nevalizi/acțiune pe bridge, `503` pentru Docker indisponibil și `504` pentru depășirea timpului fără rezultat recuperabil. Un test încheiat cu destinație inaccesibilă este un rezultat valid, returnat cu `200`.

Cerere Ping exemplificativă:

```json
{
  "source_id": "pc1",
  "target_id": "srv1",
  "target_ip": "192.168.20.10",
  "count": 4
}
```

Sursa trebuie să fie pornită, iar IP-ul țintă trebuie să aparțină unei interfețe declarate a destinației. Ping acceptă 1–4 probe și termen total 8 s. Se păstrează numărul trimis/primit, pierderile, RTT minim/mediu/maxim, accesibilitatea, timeout-ul, codul de ieșire, textul și momentul UTC. RTT este `null` dacă nu există răspunsuri.

Traceroute acceptă 1–8 hop-uri, o probă per hop și termen total 12 s. Păstrează hop-urile, IP-ul și RTT-ul fiecăruia, atingerea destinației, rezultatele parțiale, textul și momentul UTC. Un hop fără răspuns are IP și RTT `null`.

Ieșirea text este limitată la 16 KiB per test; se permite maximum o execuție de diagnosticare simultană per sursă. Colectorul și diagnosticarea trebuie coordonate pentru a evita probe suprapuse pe aceeași sursă.

**Acceptare:** API-ul controlează exclusiv NetLab, întoarce rezultate reale și gestionează validarea, concurența și indisponibilitatea Docker.

## 9. Etapa 4 — interfața web

**Stack:** Node.js LTS pentru dezvoltare, React, TypeScript, Vite și React Flow. [Ghidul oficial React Flow](https://reactflow.dev/learn) folosește pachetul `@xyflow/react`. Dependențele se fixează și se păstrează fișierul de blocare al managerului de pachete.

Interfața simplificată poate reuni într-o singură pagină:

- Topologia cu 6 noduri și 5 legături.
- Butoane pentru pornirea/oprirea laboratorului și resetare cu explicarea pierderii istoricului temporar.
- Selectarea unui nod și afișarea IP-urilor, rutelor și stării sale.
- Start/stop individual pentru containere; bridge-urile au comportament distinct.
- Formular de diagnosticare cu sursa și destinația limitate la manifest.
- Rezultatele Ping/Traceroute și erorile API.
- Graficele și alertele din etapa 5.

Deplasarea vizuală a nodurilor nu schimbă rețeaua. Starea containerului și accesibilitatea sunt afișate separat. La operațiuni în curs se afișează progres/stare de lucru, iar comenzile incompatibile sunt controlate.

Vite ascultă pe loopback și redirecționează `/api` către FastAPI; browserul folosește aceeași origine. Nu se configurează CORS larg pentru a evita rezolvarea proxy-ului.

**Acceptare:** acțiunile din browser corespund stării Docker și rezultatelor reale, iar interfața rămâne utilizabilă în timpul testelor.

## 10. Etapa 5 — monitorizare și alerte

**Stack:** Docker Stats API prin SDK, Python, Chart.js; browserul citește API-ul prin polling la 5 s.

Un singur colector backend rulează la 5 s, independent de numărul de ferestre de browser. Se păstrează maximum 60 de eșantioane per container și maximum 100 de evenimente, în memorie. Contractul pentru integrarea React este în [README.md](README.md#monitorizare-și-alerte).

Docker Stats furnizează contoarele RX/TX per interfață. Ratele se calculează folosind timpul efectiv dintre probe:

```text
rata_B_pe_s = (octeti_curenti - octeti_anteriori) / secunde_intre_probe
```

Prima probă și resetarea contoarelor produc rată `null`. Valorile lipsă nu sunt înlocuite cu zero. Graficele afișează unități și momente de eșantionare. Suma tuturor containerelor nu este prezentată ca trafic unic al rețelei, deoarece ar număra același flux de mai multe ori.

Accesibilitatea se verifică prin probe ICMP de maximum 1 s, din PC1 către R1 pe LAN A, PC2 și SRV1.

| Situație | Comportament |
| --- | --- |
| Două probe consecutive eșuate | Deschidere alertă de accesibilitate |
| O probă reușită | Închidere alertă |
| Container oprit | Alertă separată de stare |
| Aceeași stare persistă | Fără alerte duplicate |
| PC1 oprit | Accesibilitate `unknown` pentru probele dependente |
| Docker indisponibil | Date indisponibile, nu toate dispozitivele declarate offline |

Stările `running/exited` și `reachable/unreachable/unknown` sunt distincte. Backendul repornit golește istoricul și reia un singur colector.

**Acceptare:** traficul generat modifică metricile, ratele sunt corecte, iar alertele se deschid și se închid conform probelor.

## 11. Etapa 6 — testare, documentare și livrare

**Stack:** pytest și HTTPX pentru verificări automate, shell pentru integrarea Docker, verificare manuală a interfeței, Markdown pentru documentare.

Testele unitare vizează manifestul, restricțiile parametrilor, calculul ratelor și tranzițiile alertelor. Testele de integrare rulează pe mediul real Windows/WSL2/Docker Desktop și verifică rutarea, ciclul containerelor și izolarea operațiunilor.

Toate T01–T10 din specificație sunt obligatorii pentru declararea MVP-ului complet:

| Test | Ce se verifică |
| --- | --- |
| T01 | În browser: 6 noduri și 5 legături; în Docker: 4 containere și 2 bridge-uri |
| T02 | IP-uri/măști/rute corecte; manifestele invalide sunt respinse înainte de creare |
| T03 | Ping PC1 → PC2 și PC1 → SRV1: 4/4 răspunsuri; R1 la primul hop Traceroute |
| T04 | R1 oprit întrerupe legătura dintre LAN-uri, păstrează comunicația locală; pornirea restabilește legătura |
| T05 | HTTP din PC1 către SRV1 răspunde cu `200` |
| T06 | Contoare reale și rate calculate corect, inclusiv prima probă și resetarea |
| T07 | Stare actualizată în maximum 10 s; alertă după două eșecuri în maximum 15 s; închidere după succes; dependențele de PC1 tratate corect |
| T08 | `404`, `409`, `422` pentru cazurile stabilite; timpi limitați și interfață utilizabilă |
| T09 | Docker indisponibil produce `503` și date indisponibile; resetarea și start/stop repetat afectează numai NetLab |
| T10 | Acces din Windows prin localhost, API inaccesibil din LAN, istoric golit și colector unic după restart backend |

Livrarea include codul, Dockerfile-urile și scripturile, Compose, manifestul, README, evidența testelor și lista limitărilor/probleme deschise.

README trebuie să explice instalarea, pornirea, oprirea, resetarea, versiunile verificate și demonstrația:

```text
Pornire laborator → topologie → Ping/Traceroute → oprire R1
→ conexiune întreruptă și alertă → pornire R1 → recuperare
```

Estimarea din specificație este de 8 ore pentru implementare și testare, după pregătirea mediului, pentru un dezvoltator familiarizat cu stack-ul. Este optimistă, nu un termen garantat. Instalările pot adăuga cel puțin 30–60 de minute. Dacă o funcție obligatorie nu este finalizată, abaterea se documentează.

## 12. Reguli de lucru și securitate

- Frontendul și backendul ascultă pe loopback. Backendul validează Host și originea browserului pentru operațiuni de modificare.
- Accesul Docker rămâne în backend; socketul nu este expus prin HTTP și nu este montat în containerele laboratorului.
- Nu se acceptă comenzi arbitrare, scanare externă sau ținte din afara manifestului.
- Rețelele laboratorului folosesc bridge-uri fără adresă pe gazdă și fără NAT. R1 are rute doar către LAN-urile laboratorului.
- Nu se folosesc `privileged: true` sau volume cu date personale în laborator.
- Start/stop/reset vizează proiectul Compose `netlab` și resursele sale etichetate; nu se folosesc ștergeri globale precum `docker system prune`.
- Nu se folosesc rezultate fictive pentru a înlocui măsurătorile reale.
- `token.txt` este ignorat prin `.gitignore`; nu este necesar pentru a construi sau rula laboratorul și nu se distribuie colaboratorilor prin repository.
- Nu se includ tokenuri în Markdown, imagini Docker, loguri, URL-uri de remote sau comenzi de documentație.
- Fiecare colaborator folosește propriul acces GitHub. Datele de autentificare nu sunt parte din livrarea proiectului.

MVP-ul este pentru utilizare locală pe un calculator de încredere. Autentificarea, TLS, izolarea pentru mai mulți utilizatori și expunerea publică necesită o etapă separată. Containerele împart nucleul mediului Linux; latențele și traficul nu descriu performanța unei rețele fizice.

## 13. Ordinea de preluare pentru colaborator

1. Citește [docs.md](docs.md) și acest ghid.
2. Pregătește Windows, WSL2, Ubuntu și integrarea Docker; rulează verificările din secțiunea 4.
3. Verifică subrețelele Docker, Windows și VPN ale propriului calculator.
4. Pornește infrastructura Docker din secțiunea 5 și rulează `bash tests/infrastructure.sh`.
5. Demonstrează dependența comunicației de R1 și recuperarea la repornire.
6. Verifică manifestul și pornește API-ul local. Continuă cu interfața și monitorizarea.
7. Rulează T01–T10 și consemnează rezultatele reale, versiunile și abaterile.

## 14. Referințe

- [Specificația NetLab din repository](docs.md).
- [Docker Desktop — instalare pe Windows](https://docs.docker.com/desktop/setup/install/windows-install/).
- [Docker Desktop — backend WSL2 și integrarea distribuțiilor](https://docs.docker.com/desktop/features/wsl/).
- [Docker Compose — instalare și componente incluse în Desktop](https://docs.docker.com/compose/install/).
- [Docker Compose — rețele, IPAM și internal](https://docs.docker.com/reference/compose-file/networks/).
- [Docker Compose — capabilități, entrypoint și sysctls](https://docs.docker.com/reference/compose-file/container-spec/).
- [Docker Compose — comenzile CLI](https://docs.docker.com/reference/cli/docker/compose/).
- [Docker Desktop — rețelistică](https://docs.docker.com/desktop/features/networking/).
- [Microsoft Learn — rețelistică WSL și localhost](https://learn.microsoft.com/en-us/windows/wsl/networking).
- [Nginx — inițializarea imaginii oficiale](https://github.com/nginx/docker-nginx/blob/master/entrypoint/docker-entrypoint.sh).
- [React Flow — instalare și utilizare](https://reactflow.dev/learn).
- [Alpine — iproute2](https://pkgs.alpinelinux.org/packages?name=iproute2).
- [Alpine — iputils-ping](https://pkgs.alpinelinux.org/packages?name=iputils-ping).
- [Alpine — traceroute](https://pkgs.alpinelinux.org/packages?name=traceroute).
- [Alpine — curl](https://pkgs.alpinelinux.org/packages?name=curl).
