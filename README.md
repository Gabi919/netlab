# NetLab

Laborator local de rutare pentru Windows, Ubuntu WSL2 și Docker Desktop. Infrastructura pornește patru containere Linux și două rețele Docker pentru laborator.

```text
PC1 ──┐
      SW1 / LAN A ── R1 ── SW2 / LAN B ── SRV1
PC2 ──┘
```

| Serviciu | Adresă IPv4 | Rută implicită |
| --- | --- | --- |
| `pc1` | `192.168.10.10/24` | `192.168.10.254` |
| `pc2` | `192.168.10.20/24` | `192.168.10.254` |
| `r1` | `192.168.10.254/24`, `192.168.20.254/24` | Două rețele direct conectate |
| `srv1` | `192.168.20.10/24` | `192.168.20.254` |

SW1 și SW2 sunt rețelele bridge Docker `netlab_lan_a` și `netlab_lan_b`. SRV1 ascultă pe portul `80` în LAN B.

Docker Engine 29.10.1 a blocat testele dintre LAN-uri cu `internal: true`. NetLab folosește bridge-uri fără adresă IP pe gazdă și fără NAT. R1 are rute doar către cele două LAN-uri. Portul HTTP rămâne în LAN B. [Opțiunile driverului bridge](https://docs.docker.com/engine/network/drivers/bridge/)

## Pornire din Ubuntu WSL2

Pornește Docker Desktop cu integrarea Ubuntu activată. Ai nevoie de Python 3.11 sau mai nou și de modulul `venv`. Rulează comenzile din rădăcina repository-ului.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m backend.configure start --build
docker compose -f infrastructure/compose.yaml ps
```

Comanda `start` verifică mai întâi manifestul și configurația Compose. La prima pornire, `--build` construiește imaginile din Dockerfile-uri. Pentru imaginile deja construite, rulează `.venv/bin/python -m backend.configure start`.

Docker descarcă imaginile oficiale de bază și pachetele Alpine la build. Verifică disponibilitatea subrețelelor `192.168.10.0/24` și `192.168.20.0/24` dacă folosești un VPN sau ai alte rețele Docker.

## Validarea configurației

```bash
.venv/bin/python -m backend.configure validate
.venv/bin/python -m backend.configure inspect
```

`validate` compară manifestul cu Compose înainte de pornire. `inspect` citește configurația IPv4 din containerele pornite și afișează un raport JSON cu adresele, prefixele, rutele și diferențele. Codul de ieșire este 1 la erori sau diferențe. De exemplu, poți verifica un manifest de probă cu `.venv/bin/python -m backend.configure --manifest cale.json validate`.

## API local

După construirea imaginilor, pornește FastAPI din Ubuntu WSL2.

```bash
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Documentația interactivă este disponibilă local la [OpenAPI](http://127.0.0.1:8000/docs). API-ul folosește socketul Docker Desktop din Ubuntu și validează manifestul înainte de pornire și resetare. Rutele de control folosesc proiectul Compose `netlab` și dispozitivele declarate în manifest.

```bash
curl --fail http://127.0.0.1:8000/api/v1/health
curl --fail http://127.0.0.1:8000/api/v1/devices
curl --fail --json '{"source_id":"pc1","target_id":"srv1","target_ip":"192.168.20.10","count":4}' \
  http://127.0.0.1:8000/api/v1/diagnostics/ping
```

Ping acceptă 1–4 probe, iar Traceroute acceptă 1–8 hop-uri.

## Monitorizare și alerte

Backendul rulează un colector la fiecare 5 secunde. Pornește Uvicorn cu un singur proces pentru a folosi același istoric în memorie. Interfața poate citi cele două endpointuri la intervalul indicat de `interval_seconds`.

```bash
curl --fail http://127.0.0.1:8000/api/v1/monitoring
curl --fail http://127.0.0.1:8000/api/v1/alerts
```

- `/monitoring` returnează `devices`, cu maximum 60 de eșantioane per container. Fiecare eșantion are `observed_at` și o listă `interfaces`. Pe interfață, `rx_bytes` și `tx_bytes` sunt contoare, iar `rx_bytes_per_second` și `tx_bytes_per_second` sunt rate în B/s. Folosește `stats_available` pentru disponibilitatea măsurătorilor curente și tratează `null` ca lipsă de rată.
- `/alerts` include alertele deschise în `active` și ultimele 100 de evenimente în `events`, în ordine cronologică. `CONTAINER_STOPPED` semnalează un container oprit. `UNREACHABLE` apare după două probe ICMP eșuate și se închide după o probă reușită.
- `/devices` afișează separat starea containerului și accesibilitatea. PC1 testează PC2, interfața R1 din LAN A și SRV1. Cu PC1 oprit, accesibilitatea lor devine `unknown`.
- Când Docker nu răspunde, `available` devine `false`. Istoricul rămâne disponibil pentru afișare, iar valorile curente se marchează ca indisponibile. Repornirea backendului și resetarea laboratorului golesc istoricul.

Interfața React afișează graficele Chart.js și alertele (secțiunea „Interfața web”).

## Interfața web

Stack: React 19, TypeScript, Vite 7, React Flow (`@xyflow/react`) și Chart.js. Dependențele sunt fixate în `frontend/package.json` și `frontend/package-lock.json`. Ai nevoie de Node.js LTS (verificat cu Node 24).

Cu API-ul pornit pe `127.0.0.1:8000`, într-un al doilea terminal Ubuntu:

```bash
cd frontend
npm ci
npm run dev
```

Deschide [http://127.0.0.1:5173](http://127.0.0.1:5173) în browserul Windows. Vite ascultă doar pe loopback și redirecționează `/api` către FastAPI, deci browserul folosește aceeași origine și nu este nevoie de CORS. `npm run build` verifică tipurile și produce `frontend/dist/`.

Pagina unică conține:

- **Topologia** (React Flow): cele 6 noduri și 5 legături, cu IP-urile fiecărui dispozitiv, starea containerului și zonele LAN A / LAN B. Switch-urile sunt desenate cu contur întrerupt, fiind bridge-uri Docker.
- **Pornire / oprire / resetare** pentru laborator; resetarea cere confirmare, deoarece istoricul temporar se pierde.
- **Detaliile nodului selectat**: IP-urile și gateway-ul din manifest, configurația observată în container (`/devices/{id}/config`), diferențele față de manifest și start/stop individual.
- **Diagnosticarea**: sursa și destinația sunt limitate la containerele din manifest; IP-ul destinației este ales din aceeași subrețea cu sursa când există. Rezultatele Ping/Traceroute sunt cele reale, cu ieșirea brută la cerere.
- **Animațiile de trafic**: cât timp API-ul rulează testul, pachetele-cerere (albastre) pleacă pe traseul din manifest și se opresc cu ✕ la primul dispozitiv oprit. După răspuns, Ping-ul animă câte un pachet verde pentru fiecare răspuns primit, iar Traceroute animă fiecare hop real (TTL expirat în chihlimbariu, destinația în verde, hop-ul fără răspuns în roșu). Animațiile ilustrează rezultatul primit de la API; ele nu înlocuiesc măsurătorile.
- **Monitorizarea și alertele**: graficul RX/TX (Chart.js) pentru containerul ales, valorile curente, alertele active și evenimentele recente citesc `GET /api/v1/monitoring` și `GET /api/v1/alerts` la 5 s. Rata unui container este suma ratelor interfețelor sale; dacă o interfață nu are rată (prima probă, resetarea contoarelor, container oprit), punctul rămâne gol în grafic, nu zero. Pentru R1 se afișează și ratele pe `eth0`/`eth1`. Valorile curente apar doar când `available` și `stats_available` sunt `true`.
- **Probele manuale și colectorul**: colectorul de monitorizare trimite periodic probe din PC1. Un Ping/Traceroute manual din PC1 care se suprapune primește `409 LAB_BUSY`; interfața reîncearcă automat de până la 3 ori, la 1,2 s.

## Testare

```bash
.venv/bin/python -m pip install -r backend/requirements-dev.txt
.venv/bin/python -m unittest discover -s tests
bash tests/infrastructure.sh
.venv/bin/python tests/acceptance.py
```

`tests/acceptance.py` rulează T01–T09 pe API-ul și laboratorul pornite (oprește/pornește containere și resetează laboratorul). Rezultatele T01–T10 din 8 decembrie 2026 sunt în [tests/EVIDENTA_TESTE.md](tests/EVIDENTA_TESTE.md): toate trecute.

Testul verifică rutele și forwarding-ul IPv4, apoi execută Ping, Traceroute și HTTP din PC1. Oprește R1 pentru a verifica dacă serverul devine inaccesibil și PC2 rămâne accesibil. Repune serviciile în funcțiune și verifică rutele și după repornirea întregului laborator. Rulează testul când o întrerupere a laboratorului este acceptabilă.

Pe Docker Engine `29.10.1` cu Compose `v5.8.1`, am verificat 4/4 răspunsuri Ping către PC2 și SRV1, traseul `192.168.10.254 → 192.168.20.10` și HTTP `200`. Cu R1 oprit, ping-ul către SRV1 a înregistrat 100% pierderi, iar ping-ul către PC2 a primit 4/4 răspunsuri. Conectivitatea a revenit după pornirea R1 și după repornirea întregului laborator.

Pagina și logurile se pot consulta din terminal.

```bash
docker compose -f infrastructure/compose.yaml exec -T pc1 curl --noproxy '*' -fsS --max-time 5 http://192.168.20.10/
docker compose -f infrastructure/compose.yaml logs --tail=100
```

## Oprire și reluare

```bash
docker compose -f infrastructure/compose.yaml stop
.venv/bin/python -m backend.configure start
```

`stop` păstrează containerele și rețelele. `docker compose -f infrastructure/compose.yaml down` elimină containerele și rețelele NetLab.

Manifestul topologiei este în [infrastructure/topology.json](infrastructure/topology.json). Configurarea Docker Desktop și planul etapelor următoare sunt în [ghidul de implementare](GHID_DOCKER_SI_IMPLEMENTARE.md). Criteriile de acceptare pentru MVP sunt în [specificația NetLab](docs.md).
