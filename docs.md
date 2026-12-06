# NetLab

**Documentația inițială a proiectului**

Simularea și monitorizarea rețelelor informatice utilizând tehnologii de virtualizare bazate pe containere

Versiunea 0.1 — 6 decembrie 2026

Statut: specificație de pornire. Funcționalitățile descrise sunt propuse pentru implementare; documentul nu atestă existența unei aplicații sau rezultate de testare.

## 1. Scop și rezultat urmărit

NetLab este un laborator web local pentru înțelegerea rutării, diagnosticarea conectivității și observarea traficului între dispozitive virtuale. Utilizatorul controlează din browser o rețea Docker și execută teste care produc pachete reale în containere Linux.

Aplicația se adresează unui singur utilizator, într-un context educațional sau demonstrativ. Termenul „simulare” desemnează aici emularea unei rețele cu stive Linux reale; nu presupune reproducerea completă a echipamentelor fizice sau a performanței acestora.

### MVP de o zi

Prima versiune folosește o singură topologie preconfigurată: două calculatoare, două switch-uri logice, un router și un server HTTP. Include pornire și oprire, afișarea configurației IPv4, rutare statică prestabilită, Ping, Traceroute, grafice de trafic și alerte simple în interfață.

Ținta este de 8 ore de implementare și testare, pentru un dezvoltator familiarizat cu React, Python, Docker și Linux, după pregătirea mediului. Instalarea și configurarea pot adăuga cel puțin 30–60 de minute. Estimarea este optimistă, nu un termen garantat.

### Condiție de încheiere

MVP-ul este acceptabil când PC1 comunică cu serverul prin router, oprirea routerului întrerupe legătura dintre subrețele, repornirea o restabilește, iar interfața afișează rezultate și măsurători reale. Testele obligatorii sunt detaliate în secțiunea 9.

Baza documentului: conversația „Aplicație audit trafic”. Numărul dispozitivelor, adresarea, contractul API și pragurile de monitorizare de mai jos sunt propuneri tehnice de concretizare a conversației.

## 2. Cele cinci module și limitele MVP

Modulele sunt responsabilități logice în aceeași aplicație. Nu necesită cinci servicii separate. Cele trei componente tehnice sunt interfața, backendul și infrastructura Docker.

| Modul | Inclus în MVP | Dezvoltări viitoare |
| --- | --- | --- |
| 1. Gestionarea topologiei | React Flow afișează nodurile și legăturile fixe. Selectarea unui nod arată IP-urile și starea. Deplasarea vizuală nu modifică rețeaua. | Adăugare și ștergere de noduri sau legături; salvare și încărcare de topologii personalizate. |
| 2. Virtualizarea echipamentelor | Inițializare și pornire laborator; start/stop pe containere; stare Docker; resetare la configurația fixă. Switch-urile sunt rețele bridge. | Topologii multiple; imagini suplimentare; gestionarea unui număr mai mare de echipamente. |
| 3. Configurarea rețelei | IPv4, măști și rute definite în fișiere. Validare la încărcare și vizualizare în interfață. Reaplicarea rutelor la pornire. | Modificare IP/gateway/rute din interfață, detectare interactivă a duplicatelor, rutare dinamică și VLAN-uri. |
| 4. Diagnosticarea rețelei | Ping și Traceroute reale între dispozitive permise. Latență, pierderi și rezultate text. Ultimele rezultate rămân în memorie. | Istoric persistent, teste HTTP din interfață, iPerf3, captură și analiză de pachete. |
| 5. Monitorizare și alertare | Actualizare periodică; stare container și accesibilitate distincte; contoare RX/TX, rate, grafice și alerte locale. | Notificări externe, praguri configurabile, arhivare, analize și rapoarte. |

### Delimitări obligatorii

- MVP: fișiere de configurare JSON și Compose în proiect, fără bază de date și fără autentificare.
- MVP: un singur laborator activ și un singur proces backend; datele de monitorizare se pierd la repornirea backendului.
- Viitor: conturi, acces din rețea, colaborare, export PDF/CSV, topologii dinamice și istorice persistente. Acestea nu condiționează acceptarea MVP-ului.

Interfața poate avea cinci pagini: Panou general, Topologie, Dispozitive, Diagnosticare și Monitorizare. Paginile sunt moduri de prezentare și pot reuni informații din mai multe module.

## 3. Arhitectura Windows, WSL2 și Docker

### Componente și amplasare

| Nivel | Rol propus |
| --- | --- |
| Windows | Sistem gazdă. Browserul accesează interfața pe localhost. Nu este necesar dual boot. |
| Ubuntu în WSL2 | Spațiu de dezvoltare, cod, mediu Python și Node.js. Rulează FastAPI și serverul de dezvoltare React. |
| Docker Desktop | Motorul Docker cu backend WSL2 și integrarea distribuției Ubuntu. Rulează containere Linux. |
| React și React Flow | Topologie, acțiuni și rezultate. Chart.js desenează seriile de monitorizare. |
| FastAPI și Pydantic | API REST, validare, operațiuni Docker, diagnosticare și colectare periodică. Docker SDK pentru Python accesează motorul local. |

Flux de control: browser Windows → React → FastAPI → Docker Engine → containere. Traficul de test circulă separat, între containere, prin cele două bridge-uri și routerul Linux.

Propunere de porturi: React pe 127.0.0.1:5173 și FastAPI pe 127.0.0.1:8000 în WSL. În dezvoltare, React redirecționează /api către backend; browserul folosește aceeași origine. Accesul din Windows la serviciile WSL prin localhost trebuie verificat în mediul ales.

Referință pentru accesul localhost: [Microsoft Learn — rețelistică WSL](https://learn.microsoft.com/en-us/windows/wsl/networking)

Containerele Linux rulează în mediul virtual gestionat de Docker Desktop. Accesul direct din Windows la IP-urile lor nu este baza soluției: backendul execută Ping și Traceroute în containerul sursă, prin Docker exec. Browserul nu primește acces la Docker.

Referință pentru separarea rețelelor: [Docker — Networking on Docker Desktop](https://docs.docker.com/desktop/features/networking/)

### Orchestrare și sursa configurației

Compose definește infrastructura fixă; topology.json descrie ID-urile, rolurile și legăturile pentru interfață. La inițializare se verifică concordanța IP-urilor și a serviciilor. Backendul apelează Compose doar cu un proiect și o cale prestabilite pentru operațiuni globale; SDK-ul gestionează starea, acțiunile individuale, exec și stats.

Se folosește un singur motor Docker Desktop, fără instalarea unui al doilea Docker Engine în Ubuntu. Backendul verifică la pornire dacă SDK-ul ajunge la motorul corect prin integrarea locală WSL.

## 4. Topologia preconfigurată și rutarea

Propunere de topologie: PC1 și PC2 sunt conectate la SW1; SW1 este conectat la R1; R1 este conectat la SW2; SW2 este conectat la SRV1. SW1 și SW2 reprezintă două rețele Docker bridge, nu containere de switch.

| Element | Implementare și adresare | Rutare |
| --- | --- | --- |
| SW1 / LAN A | Bridge netlab_lan_a; 192.168.10.0/24 | Gateway bridge Docker: 192.168.10.1 |
| SW2 / LAN B | Bridge netlab_lan_b; 192.168.20.0/24 | Gateway bridge Docker: 192.168.20.1 |
| PC1 | Alpine cu unelte de rețea; 192.168.10.10/24 | Implicit via 192.168.10.254 |
| PC2 | Alpine cu unelte de rețea; 192.168.10.20/24 | Implicit via 192.168.10.254 |
| R1 | Linux; LAN A: 192.168.10.254/24; LAN B: 192.168.20.254/24 | IPv4 forwarding activ; ambele rețele sunt direct conectate |
| SRV1 | Nginx și iproute2; 192.168.20.10/24; HTTP pe portul 80 | Implicit via 192.168.20.254 |

Prefixul /24 înseamnă masca 255.255.255.0. Adresele sunt propuneri; înainte de inițializare se verifică suprapunerea cu alte rețele Docker, VPN sau rețele locale. Un conflict impune modificarea coerentă a fișierelor de configurare.

### Reguli de implementare

- IPAM rezervă subrețelele, gateway-urile bridge și IP-urile fixe. Ambele rețele sunt internal: true, fără publicarea portului serverului către Windows. Imaginile sunt construite înainte de izolarea laboratorului.
- Scriptul de pornire al fiecărui endpoint setează ruta implicită prin R1, înlocuind-o dacă există deja. Gateway-ul bridge .1 nu trebuie confundat cu routerul .254.
- R1 activează net.ipv4.ip_forward=1. Pentru această topologie, rutele către cele două LAN-uri sunt conectate direct; nu sunt necesare rute statice suplimentare pe router.
- Nu se presupune ordinea eth0/eth1: interfața se identifică după subrețea. Configurația se reaplică la fiecare pornire. PC1 și SRV1 nu au o altă rețea comună.

Referință pentru configurarea segmentelor: [Docker Compose — rețele, IPAM și internal](https://docs.docker.com/reference/compose-file/networks/)

Dovada rutării este dublă: Traceroute indică R1 ca prim hop, iar oprirea R1 întrerupe PC1 → SRV1, păstrând PC1 → PC2. Compatibilitatea exactă cu politicile Docker Desktop se confirmă înainte de dezvoltarea interfeței.

## 5. Cerințe și pregătirea mediului

### Cerințe de mediu

| Categorie | Cerință |
| --- | --- |
| Sistem | Windows pe 64 de biți compatibil cu versiunea instalată de Docker Desktop; se preferă Windows 11 aflat în suport. Windows 10 nu se consideră automat compatibil. |
| Hardware | Virtualizare BIOS/UEFI activă și procesor compatibil WSL2. Buget orientativ NetLab: 4 nuclee, 8 GB RAM, 10 GB liberi; recomandat 6–8 nuclee, 16 GB RAM și 20 GB liberi. |
| Infrastructură | WSL2 actualizat, distribuție Ubuntu, Docker Desktop pornit, containere Linux, integrare Ubuntu activă și Docker Compose disponibil. |
| Dezvoltare | Python cu mediu virtual, FastAPI, Pydantic, Docker SDK; Node.js LTS, React, React Flow și Chart.js. Git și editor de cod. |
| Containere | Imagini controlate pentru client, router și server. iproute2, ping și traceroute instalate în imaginile care le folosesc; curl pentru testul HTTP de integrare. |

Valorile de CPU și spațiu sunt estimări de proiect. Cerințele oficiale pentru versiunea Docker instalată prevalează. Versiunile concrete se înregistrează în README după verificare, iar dependențele se fixează în fișierele proiectului.

Cerințe oficiale: [Docker — instalare și cerințe Windows](https://docs.docker.com/desktop/setup/install/windows-install/)

Codul se păstrează preferabil în sistemul de fișiere Linux al distribuției: [Docker — bune practici WSL2](https://docs.docker.com/desktop/features/wsl/best-practices/)

### Verificări înainte de ziua de implementare

- În PowerShell: wsl --install, dacă WSL lipsește; după instalare, wsl --list --verbose trebuie să arate distribuția în versiunea 2. Repornirea poate fi necesară.
- În Docker Desktop: activarea backendului WSL2 și a integrării Ubuntu; verificarea modului Linux containers.
- În terminalul Ubuntu: docker version, docker compose version și docker run --rm hello-world trebuie să reușească; SDK-ul trebuie să răspundă la ping-ul motorului.
- Se verifică porturile 5173/8000, accesul localhost din browserul Windows, resursele disponibile și eventualele conflicte VPN/firewall.

### Cerințe nefuncționale ale MVP-ului

Interfață în română; operațiuni limitate la resursele NetLab; erori explicite la indisponibilitatea Docker; acțiuni concurente controlate; limite de timp pentru teste; grafice cu unități și momente de eșantionare. Datele lipsă se afișează ca indisponibile, fără valori inventate.

## 6. API REST propus

Prefix: /api/v1. Contractul este o propunere pentru implementare. Cererile și răspunsurile sunt JSON. ID-urile publice pc1, pc2, r1, srv1, sw1 și sw2 sunt rezolvate intern către resursele autorizate; clientul nu trimite ID-uri Docker arbitrare.

| Metodă și rută | Comportament în MVP |
| --- | --- |
| GET /health | Backend și Docker disponibile: 200; altfel 503. |
| GET /topology | nodes, links, subnets; nod: id, type, label, interfaces. |
| GET /devices | container_state, reachability, observed_at; bridge: network_state. |
| GET /devices/{id}/config | Configurație așteptată și observată: IP/CIDR, gateway, rute. |
| POST /lab/start | Validează, creează resursele lipsă și pornește laboratorul. |
| POST /lab/stop | Oprește containerele; păstrează definițiile și rețelele. |
| POST /lab/reset | Recreează doar NetLab; golește istoricul temporar. |
| POST /devices/{id}/start | Pornește și inițializează containerul selectat. |
| POST /devices/{id}/stop | Oprește numai containerul selectat; fără ștergere. |
| POST /diagnostics/ping | Ping către o interfață din topologia fixă. |
| POST /diagnostics/traceroute | Traseu IPv4 cu limite de hop și timp. |
| GET /monitoring | Maximum 60 de eșantioane per container. |
| GET /alerts | Alerte și evenimente recente; maximum 100, în memorie. |

### Răspunsuri și erori comune

200: operațiune încheiată sau rezultat de test, inclusiv destinație inaccesibilă. 404: ID necunoscut. 409: sursă oprită sau operațiune incompatibilă în curs. 422: parametri nevalizi ori acțiune nepermisă pe bridge. 503: Docker indisponibil. 504: operațiune depășită fără rezultat recuperabil.

Acțiunile sunt sincrone în MVP, cu termen de 60 s pentru laborator și 10 s pentru un dispozitiv; imaginile sunt pregătite anterior. Un blocaj nu înseamnă anularea garantată a lucrului Docker: backendul recitește starea înainte de următoarea acțiune. Nu se returnează 202 fără un mecanism de urmărire a operației.

```text
Eroare: {"error": {"code": "DOCKER_UNAVAILABLE",
"message": "Motorul Docker nu este disponibil.", "device_id": null}}
```

## 7. Diagnosticare, monitorizare și date

### Contract pentru diagnosticare

Sursa trebuie să fie un container pornit cu uneltele necesare. Cererea indică source_id, target_id și target_ip; target_ip trebuie să aparțină unei interfețe declarate a destinației. Nu se acceptă comenzi libere, hostname-uri sau adrese externe.

```text
POST /api/v1/diagnostics/ping
{"source_id":"pc1", "target_id":"srv1",
 "target_ip":"192.168.20.10", "count":4}
```

Ping: count între 1 și 4, termen total 8 s, maximum o execuție simultană per sursă. Rezultatul include source_id, target_id, target_ip, sent, received, loss_pct, rtt_min_ms, rtt_avg_ms, rtt_max_ms, reachable, timed_out, exit_code, raw_output și observed_at (UTC, ISO 8601). Latența este null dacă nu există răspunsuri.

```text
Exemplu ilustrativ, nu măsurătoare:
{"sent":4,"received":4,"loss_pct":0,"rtt_avg_ms":0.72,
 "reachable":true,"timed_out":false,"exit_code":0}
```

Traceroute folosește aceleași câmpuri de identificare, max_hops între 1 și 8, o probă per hop și termen total 12 s. Rezultatul conține hops [{ttl, ip, rtt_ms}], reached, timed_out, raw_output și observed_at. Un hop fără răspuns are ip și rtt_ms null; rezultatele parțiale sunt păstrate. Ieșirea text este limitată la 16 KiB per test.

### Colectare și semnificația metricilor

Un singur colector backend rulează la 5 s; browserul citește la 5 s fără a porni colectori suplimentari. Docker Stats furnizează contoarele RX/TX per interfață; rata în B/s este diferența de octeți împărțită la timpul efectiv dintre eșantioane. Prima probă și resetarea contoarelor produc rată null.

Monitorizarea accesibilității folosește probe ICMP de maximum 1 s: PC1 → R1 pe LAN A, PC1 → PC2 și PC1 → SRV1. PC1 este sursa probelor; dacă este oprit, accesibilitatea celorlalte dispozitive devine necunoscută. Sunt distincte stările running/exited și reachable/unreachable/unknown.

Alertă după două probe eșuate consecutive; închidere după o probă reușită. Oprirea unui container generează separat o alertă de stare. Se evită duplicatele până la schimbarea stării. Dacă Docker nu răspunde, se marchează date indisponibile, nu „toate dispozitivele offline”.

Graficele folosesc Chart.js și maximum 60 de eșantioane în memorie. Traficul este per container/interfață; suma tuturor containerelor ar număra același flux de mai multe ori. Nu se prezintă această sumă ca trafic unic al rețelei.

## 8. Planul de implementare pentru o zi

Ordinea urmărește validarea rutării înainte de construirea interfeței. Pregătirea mediului, descărcarea imaginilor și instalările se fac anterior. Intervalele sunt bugete orientative, nu rezultate deja obținute.

| Interval | Activitate | Rezultat verificabil |
| --- | --- | --- |
| 0:00–2:00 | Infrastructură și virtualizare | Compose, imagini, IP-uri și rute; PC1 → SRV1 funcționează și depinde de R1. |
| 2:00–3:00 | Configurare și validare | Manifest validat; IP-uri și rute citite; inițializare repetabilă. |
| 3:00–4:00 | API și diagnosticare | Start/stop, Ping și Traceroute reale, erori și limite de timp. |
| 4:00–5:30 | Topologie și interfață | React Flow, selectare noduri, stări și rezultate în browser. |
| 5:30–7:00 | Monitorizare și alerte | Colector unic, RX/TX, rate, grafice, probe ICMP și alerte. |
| 7:00–8:00 | Integrare, testare și README | Parcurgerea testelor obligatorii și a demonstrației; limitele observate sunt consemnate. |

### Decizii la punctele de control

După primele două ore trebuie demonstrată rutarea. Dacă nu funcționează, se investighează gateway-urile, forwarding-ul și izolarea; nu se înlocuiesc rezultatele cu date simulate. Se pot elimina finisajele vizuale și paginile redundante. Renunțarea la o funcție obligatorie se documentează ca abatere, fără a declara MVP-ul complet.

### Structura inițială a proiectului

```text
NetLab/
  backend/main.py, requirements.txt
  backend/modules/
    topology.py, virtualization.py, configuration.py
    diagnostics.py, monitoring.py
  frontend/src/pages/, src/components/, package.json, fișier de blocare
  infrastructure/compose.yaml, topology.json
  infrastructure/client/, router/, server/ — imagini și inițializare
  tests/
  README.md
```

README-ul va include versiunile verificate, instalarea, pornirea locală, oprirea, resetarea, demonstrația și problemele cunoscute. Fișierele JSON sunt configurație de proiect, nu istoric persistent al testelor.

## 9. Testare și criterii de acceptare

Testele de mai jos trebuie executate pe mediul Windows/WSL2/Docker Desktop ales. Documentul stabilește așteptări; nu raportează teste deja trecute. Se păstrează comenzile sau cererile, rezultatele și versiunile mediului în evidența de testare.

| ID | Scenariu | Criteriu de acceptare |
| --- | --- | --- |
| T01 | Pornire și topologie | Din browser se văd 6 noduri și 5 legături; cele 4 containere și cele 2 bridge-uri corespund manifestului. |
| T02 | Adresare și validare | IP-uri/măști/rute corecte; un manifest cu IP duplicat sau în afara subrețelei este respins înaintea creării resurselor. |
| T03 | Conectivitate reală | După stabilizare, Ping PC1 → PC2 și PC1 → SRV1, câte 4 probe: 4 răspunsuri și pierderi 0%. Traceroute către SRV1 indică R1 la primul hop. |
| T04 | Dependență de router | Cu R1 oprit, PC1 → SRV1 eșuează, iar PC1 → PC2 reușește. După pornirea R1, legătura între LAN-uri revine fără configurare manuală. |
| T05 | Serviciu HTTP | Din PC1, cererea curl către 192.168.20.10:80 primește HTTP 200. Este test de integrare, fără ecran HTTP obligatoriu în MVP. |
| T06 | Monitorizare reală | Se observă creșterea contoarelor la generarea traficului. Ratele respectă diferențele și intervalele; prima probă și resetarea nu produc valori negative. |
| T07 | Alerte și stări | Oprirea SRV1 actualizează starea în cel mult 10 s; două eșecuri generează alertă în cel mult 15 s. O probă reușită o închide; PC1 oprit produce unknown pentru probele dependente. |
| T08 | Validare și limite API | ID necunoscut: 404; IP extern sau count=100: 422; sursă oprită: 409. Testele sunt limitate în timp și interfața rămâne utilizabilă. |
| T09 | Motor indisponibil și resetare | Docker oprit: 503 și date indisponibile. Resetarea reface laboratorul fără să afecteze un container din alt proiect. Start/stop repetat rămâne coerent. |
| T10 | Acces local și recuperare | Interfața este accesibilă din Windows prin localhost. API-ul nu este accesibil de pe un alt dispozitiv LAN. Restartul backendului golește istoricul temporar și reia colectarea o singură dată. |

Verificările automate vizează validarea manifestului, restricțiile parametrilor și calculul ratelor/alertelor. Testele de rutare și ciclul Docker sunt teste de integrare; aspectul grafic și demonstrația sunt verificate manual. Toate T01–T10 sunt obligatorii pentru declararea MVP-ului conform acestei specificații.

## 10. Securitate și limitări

### Măsuri obligatorii în MVP

- Acces local: serviciile ascultă pe loopback. Backendul validează Host și originea browserului pentru operațiuni de modificare; se acceptă numai originile locale declarate. Proxy-ul de dezvoltare evită CORS larg; accesul LAN nu este activat.
- Accesul Docker rămâne exclusiv în backend. Nu se expune socketul Docker prin HTTP și nu se montează în containerele laboratorului. Controlul motorului este o permisiune puternică și impune limitarea backendului la un mediu local de încredere.
- Execuțiile folosesc argumente separate și comenzi prestabilite. Sunt permise doar surse și IP-uri din manifest; fără shell liber, scanare externă sau comenzi trimise de browser.
- Nu se utilizează privileged: true. NET_ADMIN se acordă numai containerelor care configurează rute; NET_RAW doar uneltelor care îl necesită. Forwarding-ul este activat în R1, nu prin modificări generale în Windows.
- Rețelele sunt interne, fără acces planificat la rețeaua fizică sau la internet. Containerele nu primesc volume cu date personale. Imaginile și dependențele au versiuni fixate și provin din surse controlate.
- Start/stop/reset vizează proiectul Compose netlab și etichetele sale. Nu se execută docker system prune sau ștergeri globale. Interfața explică pierderea datelor temporare înainte de resetare.
- Probe cu durată și volum limitate, rezultate text trunchiate și jurnal tehnic fără secrete. Backendul serializează modificările laboratorului și previne suprapunerea probelor pe aceeași sursă.

Referință pentru riscul accesului Docker: [Docker — securitatea motorului](https://docs.docker.com/engine/security/)

Referință pentru permisiunile containerelor: [Docker — capabilități Linux](https://docs.docker.com/engine/containers/run/#runtime-privilege-and-linux-capabilities)

### Limitări asumate

MVP-ul nu are autentificare, control pe roluri, TLS sau protecții pentru utilizare publică. Utilizarea este limitată la un calculator de încredere; accesul localhost nu protejează împotriva proceselor locale ostile. Containerele împart nucleul mediului Linux și nu reprezintă o izolare echivalentă cu mașini virtuale independente.

Nu se emulează fidel hardware Cisco, porturi fizice, VLAN-uri, STP, rețele wireless sau protocoale de rutare dinamică. Bridge-urile Docker sunt suficiente pentru demonstrația propusă. Latențele și traficul reflectă resursele comune ale gazdei; nu constituie măsurători de performanță pentru o rețea fizică.

Windows, WSL, Docker Desktop, VPN-ul și firewall-ul pot influența funcționarea. Traceroute poate avea hop-uri fără răspuns. Măsurătorile lipsă se disting de zero, iar starea containerului nu dovedește disponibilitatea unui serviciu.

## 11. Dezvoltări viitoare și livrare

Funcționalitățile din această secțiune sunt în afara MVP-ului de o zi. Ordinea este o propunere de evoluție, fără estimări sau angajamente de implementare.

| Etapă | Extensii propuse | Condiție înainte de extindere |
| --- | --- | --- |
| 1. Consolidare | Mai multe teste de integrare, diagnosticare HTTP în interfață, configurare de praguri și repornire dedicată per dispozitiv. | MVP verificat pe un mediu documentat; erorile de rutare și recuperare rezolvate. |
| 2. Configurare interactivă | Editare IPv4, gateway și rute; creare de noduri/legături; salvare și încărcare de topologii JSON. | Validare de consistență și plan de revenire la o configurație funcțională. |
| 3. Persistență și rapoarte | SQLite/SQLAlchemy, istoric de teste și metrici, export CSV/PDF și rapoarte. | Model de date, retenție și migrare definite. |
| 4. Acces pentru mai mulți utilizatori | Autentificare, roluri, laboratoare separate și acces la distanță. | Model de securitate separat, TLS și evaluarea izolării înainte de expunerea API-ului. |
| 5. Rețelistică avansată | VLAN-uri, OSPF/BGP, iPerf3, captură de pachete și analiză PCAP. | Fezabilitate demonstrată, buget de resurse și permisiuni revizuite. |

### Pachetul de livrare al MVP-ului

- Codul frontend și backend, manifestul topologiei, fișierul Compose, imaginile sau Dockerfile-urile și scripturile de inițializare.
- README cu pașii de instalare/pornire/oprire/resetare, versiunile verificate și limitările observate.
- Evidența testelor T01–T10 și un scenariu demonstrativ: pornire → vizualizare → Ping/Traceroute → oprire R1 → alertă → pornire R1 → recuperare.
- Lista abaterilor și a problemelor deschise, dacă există. O demonstrație cu date fictive nu înlocuiește rezultatele testelor reale.

### Trasabilitate și decizii de confirmat la implementare

Sursă de proiect: [Conversația „Aplicație audit trafic”](chatgpt-conversation://6b1068d9-d978-83ed-9e37-1366ebf404ae)

Din conversație provin scopul, cele cinci module, stackul React/FastAPI/Docker, rularea pe Windows cu WSL2, topologia fixă și amânarea autentificării, bazei de date și editării dinamice. Sursele tehnice oficiale sunt legate lângă afirmațiile relevante și au fost consultate la 6 decembrie 2026.

Adresarea, contractele API, intervalele și pragurile din acest document sunt decizii propuse. La primul test de infrastructură se confirmă versiunile, lipsa suprapunerilor de subrețele, permisiunile minime și comportamentul rutării pe calculatorul țintă.
