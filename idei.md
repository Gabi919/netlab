# Idei de îmbunătățire NetLab

Lista de idei pentru dezvoltarea aplicației, de la topologia configurabilă până la colaborare în timp real. Ideile sunt grupate în trei serii; la final sunt recomandările de prioritizare.

## Decizie de arhitectură: definirea infrastructurii

Sursa de adevăr a topologiei va fi un **manifest NetLab propriu (JSON/YAML)**. Din el se generează:

```
editor vizual → manifest NetLab (JSON/YAML) → validare
                     ├─→ docker compose     (implicit, rapid)
                     └─→ terraform .tf.json (opțional, export)
```

- Manifestul conține tot ce are nevoie aplicația: tipul dispozitivelor, rutele, poziția pe hartă.
- Docker Compose rămâne varianta implicită pentru lucrul zilnic.
- Terraform (providerul `kreuzwerker/docker`) este un format generat, folosit pentru `plan`/`apply` sau pentru rularea în cloud. Poate deveni ulterior driver de pornire (`NETLAB_DRIVER=terraform`).
- Motivul: Terraform nu acoperă configurația din interiorul dispozitivelor (rute, firewall, DHCP, OSPF) și nici metadatele interfeței. În plus, fișierul de stare se desincronizează când backendul oprește sau pornește containere prin Docker SDK.

---

## Seria 1: fundația și dispozitivele

### 1. Topologie configurabilă: orice dispozitiv, orice legătură
Topologia se descrie într-un manifest JSON/YAML: dispozitive, legături, subrețele, rute. Din el se generează automat laboratorul Docker și harta din interfață. Înainte de pornire, manifestul este validat: IP-uri duplicate, subrețele greșite, gateway-uri lipsă. Backendul și interfața nu mai au topologia scrisă în cod.

### 2. Editor vizual de rețea, cu drag & drop
O paletă cu dispozitive (PC, switch, router, server, firewall) pe care le tragi pe hartă și le legi între ele. Adresele IP, gateway-ul și rutele se setează din editor, iar rezultatul se salvează în manifest. Butonul „Aplică” arată diferențele față de laboratorul care rulează și le aplică fără repornire completă.

### 3. Mai multe tipuri de dispozitive
- **Firewall**: reguli nftables editabile; pachetele blocate apar pe hartă cu o culoare proprie.
- **Server DHCP**: împarte adrese IP; schimbul DHCP (cerere, ofertă, confirmare) se vede pe hartă.
- **Server DNS**: rezolvarea unui nume, animată pas cu pas.
- **Gateway NAT**: arată cum se schimbă adresa sursă la trecerea spre altă rețea.
- **Switch L3 cu VLAN-uri**: porturile sunt colorate după VLAN, iar traficul dintre VLAN-uri este izolat.

### 4. Rutare dinamică cu mai multe routere
Mai multe routere pe care rulează FRRouting, cu OSPF sau RIP. Interfața arată tabela de rutare a fiecărui router și cum se reface rețeaua când pică o legătură: traficul ocolește automat pe o cale alternativă.

### 5. Șabloane de topologie
Rețele gata făcute, pe care le alegi și le pornești: stea, inel, DMZ cu firewall, campus cu VLAN-uri, două sedii legate prin VPN. Pot fi folosite ca exerciții de laborator, fiecare cu un enunț.

### 6. Scenarii de defect și mod „exercițiu”
Aplicația strică ceva intenționat: oprește o interfață, șterge o rută, adaugă o regulă de firewall greșită sau introduce latență. Utilizatorul găsește problema cu ping, traceroute și monitorizarea, apoi primește un scor și explicația problemei.

### 7. Captură și inspecție de pachete
`tcpdump` se pornește pe o legătură direct din interfață. Pachetele apar într-o listă de tip Wireshark, cu antetele Ethernet, IP și ICMP/TCP (MAC-uri, TTL, porturi). Lista e sincronizată cu animația de pe hartă, iar captura se poate descărca în format `.pcap`.

### 8. Mai multe tipuri de trafic, nu doar ping
- Cereri HTTP, cu animația conexiunii TCP: deschiderea în trei pași și închiderea.
- Test de lățime de bandă cu `iperf3` între două dispozitive, cu grafic în timp real.
- Trafic de fundal continuu, ca hărțile și graficele să arate „vii”.

### 9. Condiții de rețea simulate
Pe fiecare legătură se pot seta latența, pierderea de pachete, limita de bandă și variația latenței, cu `tc netem`. Efectul se vede imediat în timpii de răspuns, în pierderi și pe grafice. Legăturile pot fi colorate după încărcare, ca o hartă termică.

### 10. Monitorizare și istoric mai bune
- Istoric salvat în SQLite, păstrat la repornire, cu grafice pe ultima oră sau ultima zi.
- Praguri de alertă configurabile: latență mare, trafic neobișnuit, pierderi peste un procent ales.
- Notificări în browser și export de rapoarte în PDF sau CSV.
- Cronologie a evenimentelor, care se poate derula înapoi la o stare din trecut.

---

## Seria 2: învățare, colaborare, fiabilitate

### 11. Lecții ghidate pas cu pas
Lecții interactive despre ARP, rutare sau ICMP, fiecare cu enunț, topologie pregătită și pași de urmat. Exemplu: „Fă ping de pe PC1 spre SRV1. De ce primul ping durează mai mult?”. Aplicația verifică prin API dacă pasul a fost făcut, apoi trece la următorul și explică ce s-a întâmplat.

### 12. Terminal web pentru fiecare dispozitiv
Click pe un nod deschide un terminal în containerul lui, direct în browser (xterm.js prin WebSocket). Acolo rulezi `ip route`, `arp -n`, `nft list ruleset`. Comenzile se pot limita la o listă permisă, ca laboratorul să rămână sigur.

### 13. Tabelele ARP și MAC, vizibile în timp real
Pe fiecare nod se afișează tabela ARP (PC-uri, router) și tabela de adrese MAC învățate (switch-uri). Se completează pe loc când pleacă primul ping, iar o intrare nouă clipește. Așa devine vizibilă diferența dintre nivelul 2 și nivelul 3.

### 14. Laboratoare salvate și restaurare
„Salvează starea” păstrează topologia, configurațiile dispozitivelor și regulile. Poți reveni oricând la o stare salvată, de exemplu după un exercițiu de defect sau pentru a compara două configurații. Laboratoarele se pot exporta ca fișier și trimite colegilor.

### 15. Mod profesor / student
- **Profesorul** creează exerciții din șabloane, le atribuie și vede progresul fiecărui student.
- **Studentul** primește laboratorul, îl rezolvă, iar rezultatul este verificat automat.
- Necesită autentificare și laboratoare izolate pentru fiecare utilizator, adică proiecte Docker separate.

### 16. Comparație înainte / după
După o modificare în rețea (regulă nouă, rută ștearsă, legătură căzută), aplicația rulează aceleași teste de conectivitate între toate perechile de dispozitive. Rezultatul este o matrice „cine poate comunica cu cine”, pusă alături de cea dinainte, cu diferențele evidențiate.

### 17. Matrice de conectivitate și hartă termică a latenței
Un tabel N×N cu ping între toate dispozitivele, actualizat periodic: verde dacă merge, roșu dacă nu, iar nuanța arată latența. Pe hartă, legăturile se colorează după latență, deci problemele de rutare se observă dintr-o privire.

### 18. Securitate de rețea în mod educativ
Scenarii controlate, care rulează doar în rețelele interne ale laboratorului:
- **ARP spoofing**: un dispozitiv se dă drept gateway, iar pe hartă se vede cum traficul e deviat;
- **scanare de porturi** spre server, urmărită în monitorizare;
- **apărarea**: reguli de firewall și alerte care detectează atacul.

### 19. API public și integrare CI
Documentație OpenAPI completă și un client în linia de comandă:

```bash
netlab up --template dmz
netlab ping pc1 srv1
```

Testele de acceptanță rulează automat la fiecare commit, în GitHub Actions, pe un laborator pornit în CI, ca regresiile să fie prinse înainte de merge.

### 20. Interfață mai bună: accesibilitate, limbă, teme
- Temă luminoasă și temă întunecată, cu comutare.
- Limba interfeței aleasă de utilizator: română sau engleză.
- Scurtături de tastatură: P pentru ping, T pentru traceroute, spațiu pentru a opri animația.
- Animații mai lente sau pas cu pas, ca pachetul să poată fi urmărit hop cu hop.
- Export al hărții ca imagine PNG sau SVG, pentru documentații și prezentări.

---

## Seria 3: protocoale noi, realism, platformă

### 21. IPv6 alături de IPv4
Fiecare dispozitiv primește și o adresă IPv6. Pe hartă se poate comuta între cele două, ca să compari ARP cu Neighbor Discovery și să vezi configurarea automată a adreselor (SLAAC). Ping-ul și traceroute merg pe ambele versiuni.

### 22. Wi-Fi simulat
Un punct de acces wireless cu clienți care se conectează și se deconectează, desenați cu linii punctate pe hartă. Semnalul slab, interferențele și roaming-ul între două puncte de acces se simulează prin pierderi și latențe variabile.

### 23. VPN între două sedii
Un șablon cu două rețele separate printr-o rețea „internet” simulată, legate printr-un tunel WireGuard. Pe hartă se vede pachetul original intrând în tunel criptat, apoi ieșind decriptat la celălalt capăt.

### 24. Servicii reale pe servere
Pe servere pot rula, la alegere, o bază de date, un mail server simplu, un server FTP sau un load balancer cu mai multe servere web în spate. Se vede cum se distribuie cererile între servere și ce se întâmplă când unul cade.

### 25. Calitatea serviciului (QoS)
Traficul se împarte în priorități (voce/video față de descărcări), cu reguli `tc` pe router. Graficele arată cum traficul prioritar își păstrează latența mică chiar și când legătura este aglomerată.

### 26. Multicast și broadcast vizibile
Animația arată cum un broadcast (de exemplu o cerere ARP) ajunge la toate dispozitivele din LAN și se oprește la router. Un flux multicast ajunge doar la abonați, după ce aceștia se înscriu prin IGMP.

### 27. Calculator de subrețele integrat
Introduci un spațiu de adrese și numărul de dispozitive de pe fiecare segment, iar aplicația propune împărțirea în subrețele cu măști de lungime variabilă. Planul se aplică direct în manifest, iar suprapunerile și adresele irosite sunt semnalate.

### 28. Asistent AI pentru diagnostic
Un panou în care întrebi „De ce nu ajunge PC1 la SRV1?”. Asistentul analizează topologia, tabelele de rutare, regulile de firewall și testele recente, apoi explică problema și propune o corectură. Corectura se aplică doar după confirmarea utilizatorului.

### 29. Pluginuri pentru tipuri noi de dispozitive
Un format standard prin care oricine adaugă un dispozitiv nou fără să modifice nucleul aplicației. Un plugin conține imaginea Docker, iconița, câmpurile de configurare și comenzile de verificare. Pluginurile pot fi partajate între echipe.

### 30. Laboratoare în cloud și colaborare în timp real
Pe lângă rularea locală, laboratorul poate porni pe un server sau în cloud, folosind exportul Terraform. Mai mulți utilizatori pot deschide aceeași hartă simultan, cu cursorul fiecăruia vizibil, ca într-un document partajat. Util pentru lucrul în echipă sau la ore la distanță.

---

## Prioritizare recomandată

| Prioritate | Idei | De ce |
|---|---|---|
| **Fundație** | 1 → 2 → 3 → 4, plus 29 | Fără manifest, fiecare extindere ar trebui scrisă separat pentru fiecare rețea. Formatul de pluginuri hotărăște cum se adaugă orice dispozitiv nou. |
| **Vizualizare** | 13, 17, 26, 21, 12 | Se leagă direct de scopul proiectului: să vezi cum circulă datele. Sunt relativ ușor de făcut. |
| **Valoare educativă** | 6, 7, 9, 11, 27 | Transformă laboratorul într-un instrument de învățare. Pot fi făcute în paralel după ideea 1. |
| **Predare și echipă** | 14, 15, 19 | Mod profesor/student, laboratoare salvate și teste automate în CI. |
| **Extinderi avansate** | 5, 8, 10, 16, 18, 20, 22–25, 28, 30 | După ce fundația este stabilă. |
