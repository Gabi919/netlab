# Pornirea locală a aplicației NetLab

Pornește Docker Desktop în Windows, apoi laboratorul Docker, API-ul FastAPI și interfața Vite din Ubuntu WSL2. Lasă deschise cele două terminale în care rulează API-ul și interfața.

```mermaid
flowchart LR
    W[Browser Windows] -->|127.0.0.1:5173| F[Vite și React]
    F -->|/api către 127.0.0.1:8000| B[FastAPI]
    B -->|Socket Docker| D[Docker Desktop]
    D --> L[PC1, PC2, R1 și SRV1]
```

| Componentă | Unde rulează | Cum o accesezi |
| --- | --- | --- |
| Interfața React | Terminalul 2 din Ubuntu | [Aplicația NetLab](http://127.0.0.1:5173) |
| API-ul FastAPI | Terminalul 1 din Ubuntu | [Documentația API](http://127.0.0.1:8000/docs) |
| PC1, PC2, R1 și SRV1 | Docker Desktop | Din interfața NetLab sau prin `docker compose exec` |

## Pregătirea calculatorului

În Docker Desktop, activează backendul WSL 2 și integrarea cu **Ubuntu**, apoi aplică setările. Folosește modul pentru containere Linux. Docker Desktop furnizează motorul și Compose. [Configurarea Docker Desktop pentru WSL2](https://docs.docker.com/desktop/features/wsl/)

În CMD sau PowerShell, verifică dacă Ubuntu apare cu `VERSION 2`, apoi intră în distribuție.

```cmd
wsl --list --verbose
wsl -d Ubuntu
```

În Ubuntu ai nevoie de Python 3.11 sau mai nou, `venv`, Git și curl. Dacă lipsesc, instalează pachetele.

```bash
sudo apt update
sudo apt install -y python3 python3-venv git curl ca-certificates
```

Dacă ai deja proiectul, intră în `~/netlab-app` sau în directorul în care l-ai clonat. Pentru o copie nouă, rulează aceste comenzi din Ubuntu.

```bash
git clone https://github.com/Gabi919/netlab.git ~/netlab-app
cd ~/netlab-app
```

Verifică accesul la Docker și disponibilitatea Node.js din același terminal.

```bash
docker version
docker compose version
python3 --version
node --version
npm --version
```

Pentru interfață, folosește **Node.js 24 LTS în Ubuntu**. Dacă `node --version` nu funcționează, instalează `nvm` în Ubuntu și activează Node 24. [Instrucțiunile nvm](https://github.com/nvm-sh/nvm#installing-and-updating) · [Node.js LTS](https://nodejs.org/en/download)

```bash
curl -fsSL https://raw.githubusercontent.com/nvm-sh/nvm/v0.41.0/install.sh | bash
source ~/.bashrc
nvm install 24
nvm use 24
node --version
```

## Terminalul 1 pentru Docker și backend

Pornește Docker Desktop și rulează comenzile de mai jos din rădăcina repository-ului. Primul build descarcă imaginile de bază și pachetele Linux.

```bash
cd ~/netlab-app
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m backend.configure start --build
docker compose -f infrastructure/compose.yaml ps
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

În `docker compose ps` trebuie să apară patru servicii pornite: `pc1`, `pc2`, `r1` și `srv1`. Comanda `start` validează manifestul, construiește imaginile când primește `--build` și pornește containerele în fundal. Uvicorn rulează în prim-plan și pornește colectorul de monitorizare. Lasă terminalul deschis.

La pornirile următoare, din rădăcina proiectului, folosește `.venv/bin/python -m backend.configure start` dacă imaginile sunt deja construite. Repetă instalarea dependențelor Python când se schimbă `backend/requirements.txt` și folosește `--build` când se schimbă Dockerfile-urile sau fișierele copiate în imagini.

## Terminalul 2 pentru interfața web

Deschide un al doilea terminal Ubuntu. Dacă ai instalat Node.js cu `nvm`, rulează `nvm use 24` înainte de `npm`.

```bash
cd ~/netlab-app/frontend
npm ci
npm run dev
```

Lasă și acest terminal deschis. În browserul Windows, deschide [NetLab](http://127.0.0.1:5173). Vite redirecționează cererile `/api` către backendul de pe portul `8000`. La pornirile următoare poți rula direct `npm run dev` din `frontend`. Repetă `npm ci` după schimbarea `package-lock.json`.

## Verificarea aplicației

Din browser ar trebui să vezi topologia cu șase noduri. Alege **PC1** ca sursă și **SRV1** ca destinație, apoi rulează Ping. Traceroute către SRV1 ar trebui să afișeze R1 la primul hop. Graficul primește eșantioane la fiecare 5 secunde, iar ratele au nevoie de două eșantioane succesive.

Pentru o verificare din terminal, deschide încă un shell Ubuntu și rulează comenzile din rădăcina proiectului.

```bash
docker compose -f infrastructure/compose.yaml ps
curl --fail http://127.0.0.1:8000/api/v1/health
curl --fail http://127.0.0.1:5173/api/v1/health
docker compose -f infrastructure/compose.yaml exec -T pc1 curl --fail --max-time 5 http://192.168.20.10/
```

Cele două verificări `health` confirmă accesul direct la backend și accesul prin proxy-ul Vite. Serverul HTTP SRV1 este accesibil în laborator, inclusiv din PC1 prin R1.

Pentru testele automate, instalează dependențele de test și rulează din rădăcina proiectului.

```bash
.venv/bin/python -m pip install -r backend/requirements-dev.txt
.venv/bin/python -m unittest discover -s tests
```

Pentru scenariile Docker și API folosește `bash tests/infrastructure.sh` sau `.venv/bin/python tests/acceptance.py` după pornire. Rulează-le când poți întrerupe laboratorul. [Instrucțiunile și rezultatele testelor](tests/EVIDENTA_TESTE.md)

## Oprirea și reluarea

1. Apasă **Ctrl+C** în terminalul Vite.
2. Apasă **Ctrl+C** în terminalul Uvicorn.
3. Oprește containerele din rădăcina proiectului.

```bash
docker compose -f infrastructure/compose.yaml stop
```

`stop` păstrează containerele și rețelele. Pentru a le elimina, rulează `docker compose -f infrastructure/compose.yaml down`. Imaginile construite rămân disponibile. La următoarea pornire, repetă secțiunile pentru cele două terminale.

## Probleme la pornire

| Simptom | Ce verifici |
| --- | --- |
| `docker` lipsește sau `docker version` afișează doar Client | Pornește Docker Desktop și aplică integrarea cu Ubuntu. Redeschide terminalul WSL. |
| `node: command not found` sau `npm` vine din `/mnt/c/` | Activează Node.js 24 în Ubuntu cu `nvm use 24`, apoi verifică `command -v node` și `command -v npm`. |
| Portul `8000` sau `5173` este deja ocupat | Rulează `ss -ltnp` în Ubuntu și oprește instanța NetLab anterioară din terminalul ei. Folosește porturile din ghid, deoarece Vite direcționează API-ul către `8000`. |
| Interfața se deschide, dar nu afișează dispozitivele | Verifică `curl --fail http://127.0.0.1:8000/api/v1/health` și `docker compose -f infrastructure/compose.yaml ps`. |
| Un container se oprește imediat | Consultă `docker compose -f infrastructure/compose.yaml logs --tail=80` din rădăcina proiectului. |
| Docker raportează suprapunerea subrețelelor | Verifică dacă LAN-urile `192.168.10.0/24` și `192.168.20.0/24` sunt folosite deja de Docker sau VPN. Consultă [ghidul Docker](GHID_DOCKER_SI_IMPLEMENTARE.md) dacă trebuie adaptată adresarea. |
