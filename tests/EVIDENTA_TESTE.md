# Evidența testelor NetLab — T01–T10

Data: 8 decembrie 2026. Toate testele au rulat pe mediul real Windows / WSL2 / Docker Desktop, cu trafic real între containere.

**Rezultat: T01–T10 trecute (toate criteriile din [docs.md](../docs.md), secțiunea 9).**

## Mediu

| Componentă | Versiune |
| --- | --- |
| Docker Desktop | 4.101.0 (247714), backend WSL 2 |
| Docker Engine / Compose | 29.10.1 / v5.8.1 |
| WSL / kernel | 2.7.10.0 / 6.18.33.2 |
| Ubuntu | 26.04 LTS |
| Python / FastAPI / Uvicorn / Docker SDK | 3.14.4 / 0.165.2 / 0.56.0 / 7.2.0 |
| Node.js / React / Vite / React Flow / Chart.js | 24.22.2 / 19.1.1 / 7.1.5 / 12.8.4 / 4.5.0 |
| Cod testat | `main` la `79ae4ed`, plus modificările din commit-ul care adaugă această evidență |

## Cum se rulează

Cu laboratorul, API-ul (`127.0.0.1:8000`) și interfața (`127.0.0.1:5173`) pornite, din rădăcina repository-ului:

```bash
.venv/bin/python -m unittest discover -s tests      # teste unitare: 19/19
bash tests/infrastructure.sh                         # rutare, HTTP, întrerupere R1, restart
.venv/bin/python tests/acceptance.py --json tests/results/acceptance.json   # T01–T09 pe API + Docker
```

`tests/acceptance.py` oprește/pornește containere și resetează laboratorul; se rulează doar când o întrerupere este acceptabilă. Ieșirea completă a rulării finale: [results/acceptance-2026-12-08.log](results/acceptance-2026-12-08.log) (și [.json](results/acceptance-2026-12-08.json)). Docker oprit (T09) și T10 au fost verificate manual, cu comenzile de mai jos.

## Rezultate

| Test | Rezultat | Dovezi (valori măsurate) |
| --- | --- | --- |
| **T01** Pornire și topologie | TRECUT | API: 6 noduri, 5 legături. Docker: containerele `pc1`, `pc2`, `r1`, `srv1` pornite, bridge-urile `netlab_lan_a`, `netlab_lan_b`, identice cu manifestul. Browser: topologia afișează cele 6 noduri și 5 legături, cu IP-urile și starea fiecăruia. |
| **T02** Adresare și validare | TRECUT | Configurația observată în containere (`/devices/{id}/config`) nu are diferențe față de manifest: PC1 `192.168.10.10/24` default via `.254`, PC2 `192.168.10.20/24`, R1 `192.168.10.254/24` + `192.168.20.254/24` fără rută implicită, SRV1 `192.168.20.10/24` default via `192.168.20.254`; IPAM SW1/SW2 corect. `backend.configure start` cu manifest cu IP duplicat și cu IP în afara subrețelei: respins cu mesaj explicit; niciun container creat sau recreat. |
| **T03** Conectivitate reală | TRECUT | Ping PC1 → PC2 4/4, 0% pierderi, RTT mediu 0,116 ms. Ping PC1 → SRV1 4/4, 0%, 0,186 ms. Traceroute PC1 → SRV1: `192.168.10.254 → 192.168.20.10` (R1 la primul hop). |
| **T04** Dependență de router | TRECUT | R1 oprit prin API: PC1 → SRV1 0/4, PC1 → PC2 4/4. După pornirea R1: PC1 → SRV1 4/4, ruta PC1 rămâne `default via 192.168.10.254`, fără intervenție manuală. Repetat și în `tests/infrastructure.sh` și din interfață. |
| **T05** Serviciu HTTP | TRECUT | `curl http://192.168.20.10:80` din PC1: HTTP 200. |
| **T06** Monitorizare reală | TRECUT | Contoarele R1 cresc la trafic (RX 4037 → 6683 B, TX 2461 → 5107 B). Rata = diferență / interval verificată pe 188 de perechi de eșantioane (toleranță 15%); 0 rate negative în 86 de eșantioane; prima probă fără rată; 14 resetări de contoare (containere repornite) raportate ca rată lipsă, nu negativă. În interfață, graficul lasă gol cât containerul e oprit. |
| **T07** Alerte și stări | TRECUT | SRV1 oprit: starea în `/devices` actualizată în 0,1 s (≤ 10 s); alertă `UNREACHABLE` după 10,2 s (≤ 15 s, două probe eșuate); `CONTAINER_STOPPED` deschisă. După pornire, alertele se închid la prima probă reușită (3,9 s); 0 alerte active. PC1 oprit: PC2, R1, SRV1 `reachability = unknown`, fără alerte false. Interfața afișează alertele și evenimentele. |
| **T08** Validare și limite API | TRECUT | ID necunoscut: 404 (`DEVICE_NOT_FOUND`) pentru GET și POST. IP extern `8.8.8.8`: 422 (`INVALID_TARGET_IP`); `count=100`, `max_hops=30`, câmp suplimentar (comandă arbitrară): 422; țintă bridge: 422 (`BRIDGE_ACTION`). Sursă oprită (PC2): 409 (`SOURCE_NOT_RUNNING`). Ping 4 probe: 3,2 s; Traceroute cu R1 oprit: 1,2 s (limite 8 s / 12 s). În timpul suitei, interfața a rămas utilizabilă: un Ping lansat din browser pe sursa ocupată a primit mesaj clar, iar monitorizarea a continuat. |
| **T09** Motor indisponibil și resetare | TRECUT | **Docker Desktop oprit** (manual): `/health` și `/devices` → 503 `DOCKER_UNAVAILABLE`; `/monitoring` și `/alerts` → `available: false`, istoric păstrat, nicio alertă falsă; interfața afișează „Motorul Docker nu este disponibil”, topologia cu stări „necunoscut” și valorile curente indisponibile. După repornirea Docker: `/health` 200 în 12 s, `/lab/start` reface laboratorul, monitorizarea reia. **Resetare:** containerele NetLab recreate și pornite, istoricul golit (0 eșantioane), containerul de test din alt proiect (`alt-proiect`) neatins. **Start/stop repetat:** 3 cicluri laborator + stop/start dublu pe R1, stări API și Docker coerente; conectivitate finală 4/4. |
| **T10** Acces local și recuperare | TRECUT | Socket-uri doar pe loopback: `127.0.0.1:8000`, `127.0.0.1:5173`. Din Windows prin `localhost`: pagina HTTP 200, `/api/v1/health` 200. Din IP-ul LAN al Windows (`172.30.201.248`) și din IP-ul WSL: API și interfață inaccesibile. Header `Host` străin → 400 `INVALID_HOST`; POST cu `Origin` străin → 403 `INVALID_ORIGIN`. Restart backend: istoric golit (18 → 1 eșantion per container, 2 → 0 evenimente); după 26 s, 6 eșantioane R1 la intervale de exact 5,0 s (un singur colector). |

## Comenzi folosite pentru verificările manuale

```bash
# T10 — legare pe loopback și acces
ss -ltn | grep -E ':(8000|5173)'
curl -m 3 http://$(ip -4 -o addr show eth0 | awk '{print $4}' | cut -d/ -f1):8000/api/v1/health   # refuzat
curl -H 'Host: 192.168.1.50:8000' http://127.0.0.1:8000/api/v1/health                            # 400
curl -X POST -H 'Origin: http://evil.example' http://127.0.0.1:8000/api/v1/lab/stop                # 403
cmd.exe /c "curl.exe http://localhost:5173/api/v1/health"                                          # 200 din Windows
cmd.exe /c "curl.exe -m 3 http://<IP-LAN-Windows>:8000/api/v1/health"                              # inaccesibil

# T09 — Docker oprit
taskkill.exe /F /IM "Docker Desktop.exe"; wsl.exe --terminate docker-desktop
curl -w ' %{http_code}' http://127.0.0.1:8000/api/v1/health                                        # 503
```

## Observații și limitări

- **Rețele fără `internal: true`.** Pe Docker Engine 29.10.1, `internal: true` blochează traficul rutat prin R1. Bridge-urile sunt fără NAT și fără porturi publicate, iar R1 nu are rută implicită (vezi README).
- **Probele manuale și colectorul folosesc aceeași sursă (PC1).** O probă manuală suprapusă primește `409 LAB_BUSY`. Interfața și `tests/acceptance.py` reîncearcă automat. Cât timp suita de acceptanță ține PC1 ocupat continuu, un Ping din browser poate rămâne cu mesajul de sursă ocupată; comportamentul este controlat, nu o eroare.
- **„Alt dispozitiv LAN” (T10)** a fost simulat prin cereri către IP-ul LAN al calculatorului Windows, fără un al doilea dispozitiv fizic. În modul de rețea WSL implicit (NAT, fără `.wslconfig`), porturile WSL nu sunt expuse în LAN; dacă se activează rețeaua `mirrored` sau port proxy, testul trebuie repetat.
- **Interfața:** în timpul T09 s-a corectat afișarea cu Docker oprit (topologia rămâne vizibilă, din manifest, cu stări „necunoscut”).
