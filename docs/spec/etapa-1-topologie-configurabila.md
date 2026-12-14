# Etapa 1: Topologie configurabilă, dispozitive noi și editor vizual

## Problema

**Studentul** poate folosi acum o singură **Topologie**, fixă: două **PC**-uri, un router și un server, în două LAN-uri. Nu poate adăuga un dispozitiv, nu poate schimba o adresă sau o rută și nu poate construi rețeaua pe care o studiază la curs (o DMZ cu firewall, o rețea cu DHCP, un campus cu VLAN-uri). Rețeaua este descrisă în două locuri care trebuie ținute sincronizate de mână, iar backendul refuză orice topologie diferită de cea inițială. Studentul nu poate nici exersa greșelile tipice (rută lipsă, gateway greșit, regulă de firewall prea strictă), pentru că nu are cum să le introducă.

## Soluția

Topologia devine liberă. **Studentul** își construiește rețeaua pe hartă, în **Mod Editare**: trage **Dispozitive** din paletă, le leagă, setează adrese, rute și configurația dispozitivelor noi, apoi pornește **Laboratorul** și o folosește în **Mod Laborator**, cu ping, traceroute, animații și monitorizare, la fel ca acum. Pe lângă PC, switch, router și server, pot fi folosite firewall, server DHCP și DNS, gateway NAT spre un **Internet simulat** și switch gestionat cu VLAN-uri. Topologiile se salvează și se încarcă, iar aplicația vine cu **Șabloane**, printre care **Șablonul clasic**, care reproduce rețeaua de azi. Greșelile de structură împiedică pornirea; greșelile logice sunt semnalate, dar laboratorul pornește, ca studentul să le descopere singur.

## Povestiri de utilizator

### Topologie și fișierul ei

1. Ca **Student**, vreau ca întreaga rețea să fie descrisă într-un singur fișier, ca harta, containerele Docker și testele să nu fie niciodată în dezacord.
2. Ca **Student**, vreau ca **Laboratorul** să pornească din orice **Topologie** validă, nu doar din cea clasică, ca să pot construi rețelele de la curs.
3. Ca **Student**, vreau să import o topologie scrisă de mână în YAML, ca s-o pot scrie într-o formă mai ușor de citit atunci când nu folosesc editorul.
4. Ca **Student**, vreau ca tipurile de dispozitive să aibă numele pe care le văd pe hartă (pc, switch, router, server, firewall, dhcp, dns, nat), ca fișierul și interfața să folosească aceleași cuvinte.
5. Ca **Student** cu un fișier de topologie mai vechi, vreau ca vechiul tip „client” să fie acceptat în continuare, ca topologiile salvate să meargă.
6. Ca **Student**, vreau o limită de 20 de dispozitive pe topologie, ca laboratorul să ruleze pe laptopul meu.
7. Ca **Student**, vreau ca fișierul să aibă un număr de versiune, ca aplicația să-mi spună când o topologie a fost făcută pentru un format mai vechi.

### Adresare și rute

8. Ca **Student**, vreau ca editorul să-mi propună următoarea adresă IP liberă din subrețea când conectez un dispozitiv, ca să nu calculez adresele de mână.
9. Ca **Student**, vreau să pot schimba orice adresă propusă, ca să exersez adresarea și să creez conflicte intenționat.
10. Ca **Student**, vreau să setez un **PC** să-și ia adresa prin DHCP când segmentul are server DHCP, ca să văd configurarea automată în acțiune.
11. Ca **Student**, vreau rute statice calculate automat din topologie, ca o rețea abia construită să meargă fără muncă în plus.
12. Ca **Student**, vreau să pot edita sau șterge rutele calculate, ca să creez defecte de rutare și să le diagnostichez.
13. Ca **Student**, vreau ca gateway-ul fiecărui **PC** să fie propus automat din routerul segmentului, ca dispozitivele să poată ieși din LAN.

### Validare

14. Ca **Student**, vreau ca aplicația să refuze pornirea unei topologii cu erori de structură (IP duplicat, adresă în afara subrețelei, subrețele suprapuse, legătură spre un dispozitiv necunoscut, prea multe dispozitive), ca să nu primesc niciodată o eroare Docker de neînțeles.
15. Ca **Student**, vreau ca greșelile logice (rută lipsă, gateway care nu e router, subrețea inaccesibilă, firewall care blochează tot) să fie semnalate ca avertismente care nu blochează pornirea, ca să le pot descoperi efectele în laborator.
16. Ca **Student**, vreau ca fiecare eroare și avertisment să numească dispozitivul și câmpul implicat, în română, ca să știu exact ce să corectez.
17. Ca **Student**, vreau să văd erorile și avertismentele lângă nodul respectiv pe hartă, ca să le găsesc fără să citesc o listă.

### Laborator: pornire, oprire, aplicare

18. Ca **Student**, vreau să ruleze un singur **Laborator** odată, ca încărcarea altei topologii s-o înlocuiască clar pe cea curentă.
19. Ca **Student**, vreau să modific topologia doar cât timp **Laboratorul** e oprit, ca ce rulează să corespundă mereu cu ce văd.
20. Ca **Student**, vreau ca configurația Docker a laboratorului să fie generată din topologie la fiecare pornire, ca să nu editez niciodată fișiere Docker.
21. Ca **Student**, vreau ca laboratorul să rămână izolat de rețeaua mea reală și de internet, ca experimentele să nu afecteze nimic din afară.
22. Ca **Student**, vreau ca pornirea, oprirea și resetarea laboratorului să atingă doar containerele și rețelele NetLab, ca celelalte proiecte Docker să rămână în siguranță.

### Switch-uri

23. Ca **Student**, vreau ca un **Switch simplu** să fie un segment L2 obișnuit pentru o singură subrețea, ca rețelele mici să pornească repede.
24. Ca **Student**, vreau să aleg un **Switch gestionat** când am nevoie de VLAN-uri, ca să împart un segment fizic în mai multe rețele logice.
25. Ca **Student**, vreau să atribui porturile switch-ului unor VLAN-uri și să marchez porturile trunk, ca să construiesc o rețea de campus.
26. Ca **Student**, vreau ca un switch gestionat să ruteze între VLAN-uri (L3), ca să văd rutarea inter-VLAN fără un router în plus.
27. Ca **Student**, vreau ca legăturile și porturile să fie colorate pe hartă după VLAN, ca să văd ce dispozitive împart o rețea logică.
28. Ca **Student**, vreau ca dispozitivele din VLAN-uri diferite să nu poată comunica fără rutare, ca izolarea VLAN să fie reală, nu simulată.

### Firewall

29. Ca **Student**, vreau să adaug un firewall între două segmente, ca să construiesc o DMZ.
30. Ca **Student**, vreau să definesc regulile firewall-ului într-un formular (sursă, destinație, protocol, port, permite/blochează) și o politică implicită, ca să nu fie nevoie să știu sintaxa nftables.
31. Ca **Student**, vreau să văd configurația nftables reală generată din regulile mele, ca să învăț sintaxa folosită în practică.
32. Ca **Student**, vreau ca un pachet blocat de firewall să fie desenat pe hartă cu o culoare proprie și să se oprească la firewall, ca să văd exact unde e aruncat traficul.
33. Ca **Student**, vreau ca ping și traceroute printr-un firewall să raporteze clar „blocat”, ca să deosebesc o blocare de firewall de un defect de rutare.

### DHCP și DNS

34. Ca **Student**, vreau să adaug un server DHCP și DNS pe un segment, ca să văd cum se configurează automat dispozitivele.
35. Ca **Student**, vreau să setez într-un formular intervalul de adrese DHCP, gateway-ul și serverul DNS pe care le oferă, ca să controlez ce primesc clienții.
36. Ca **Student**, vreau să definesc nume DNS pentru dispozitive, ca să pot da ping la „srv1” în loc de o adresă.
37. Ca **Student**, vreau să văd configurația dnsmasq generată, ca să învăț cum se configurează un server DHCP/DNS real.
38. Ca **Student**, vreau ca schimbul DHCP (discover, offer, request, acknowledge) să fie animat când pornește un PC pe DHCP, ca să văd cei patru pași.
39. Ca **Student**, vreau să văd ce adresă a primit fiecare client DHCP, pe nod și în detalii, ca să verific alocarea.

### NAT și Internet simulat

40. Ca **Student**, vreau să adaug un gateway NAT între LAN-ul meu și un **Internet simulat**, ca să văd traducerea adreselor fără să ies din laborator.
41. Ca **Student**, vreau ca **Internetul simulat** să conțină cel puțin un server public fictiv, ca să am ce accesa „pe internet”.
42. Ca **Student**, vreau ca animația să arate cum se schimbă adresa sursă a pachetului la gateway-ul NAT, ca să înțeleg traducerea.
43. Ca **Student**, vreau să văd tabela de traducere NAT a gateway-ului, ca să leg animația de starea reală.

### Editor vizual

44. Ca **Student**, vreau o singură hartă cu **Mod Editare** și **Mod Laborator**, ca să construiesc și să testez în același loc.
45. Ca **Student**, vreau ca **Modul Editare** să fie disponibil doar cât timp laboratorul e oprit, cu un mesaj clar altfel, ca să nu fiu surprins de modificări care nu se aplică.
46. Ca **Student**, vreau o paletă de tipuri de dispozitive pe care să le trag pe hartă, ca să construiesc rețele vizual.
47. Ca **Student**, vreau să leg două dispozitive trăgând de la unul la altul, ca să creez legături repede.
48. Ca **Student**, vreau să pot șterge dispozitive și legături, ca să corectez greșelile.
49. Ca **Student**, vreau un panou lateral cu câmpurile dispozitivului selectat (etichetă, adrese, gateway, rute, configurație specifică tipului), ca să-l configurez fără să părăsesc harta.
50. Ca **Student**, vreau ca pozițiile nodurilor să fie salvate odată cu topologia, ca aranjarea mea să se păstreze.
51. Ca **Student**, vreau ca nodurile fără poziție să fie aranjate automat și un buton „Aranjează”, ca topologiile scrise de mână să arate ordonat.
52. Ca **Student**, vreau să văd ce s-a schimbat față de ultima versiune salvată înainte să pornesc laboratorul, ca să știu ce urmează să rulez.

### Salvare, încărcare, șabloane

53. Ca **Student**, vreau să-mi salvez topologia cu un nume, ca să revin la ea.
54. Ca **Student**, vreau să încarc una din topologiile salvate, ca să devină cea activă.
55. Ca **Student**, vreau să pornesc de la un **Șablon** (clasic, DMZ cu firewall, LAN cu DHCP/DNS, NAT spre internetul simulat, campus cu VLAN-uri), ca să nu pornesc de la o hartă goală.
56. Ca **Student**, vreau ca încărcarea unui șablon să nu modifice niciodată șablonul în sine, ca să pot oricând să o iau de la capăt.
57. Ca **Student**, vreau să export o topologie ca fișier și s-o import înapoi, ca s-o pot împărtăși colegilor.

### Monitorizare și diagnostic

58. Ca **Student**, vreau ca probele de monitorizare să meargă pentru orice topologie, ca alertele să nu depindă de numele dispozitivelor.
59. Ca **Student**, vreau ca sursa probelor să fie aleasă automat (primul **PC**) și să poată fi schimbată în topologie, ca monitorizarea să meargă implicit și s-o pot totuși controla.
60. Ca **Student**, vreau ca orice dispozitiv cu adresă IP să fie țintă a probelor, ca să fiu alertat despre orice dispozitiv care devine inaccesibil.
61. Ca **Student**, vreau ca ping și traceroute să accepte orice două dispozitive din topologia activă, ca diagnosticul să meargă în propriile mele rețele.
62. Ca **Student**, vreau ca drumul pachetelor pentru animații să fie calculat din topologia activă, inclusiv prin firewall-uri, gateway-uri NAT și switch-uri gestionate, ca animația să urmeze drumul real.

### Compatibilitate și calitate

63. Ca **Student**, vreau ca **Șablonul clasic** să se comporte exact ca laboratorul de azi, ca ce am învățat și testele existente să rămână valabile.
64. Ca membru al echipei, vreau ca testele de acceptanță T01–T10 să treacă în continuare pe șablonul clasic, ca nimic din ce merge azi să nu se strice.
65. Ca membru al echipei, vreau ca fiecare tip nou de dispozitiv să aibă propriile teste de acceptanță pe propriul șablon, ca regresiile să fie prinse.

## Decizii de implementare

- **Topologia este sursa unică de adevăr** (ADR 0001). Fișierul de topologie existent evoluează; nu se creează un format nou. Backendul, interfața și generatorul citesc doar din el. Listele de dispozitive și legături fixate în cod dispar, inclusiv sursa și țintele probelor din monitorizare.
- **Format**: JSON, cu un câmp `version` și validat cu o JSON Schema. YAML este acceptat doar la import și este convertit în JSON.
- **Modelul topologiei** se extinde cu:
  - tipuri de **Dispozitiv**: `pc`, `switch`, `router`, `server`, `firewall`, `dhcp`, `dns`, `nat`; `client` rămâne alias pentru `pc` și se normalizează la citire;
  - tipul de switch: simplu sau gestionat (ADR 0002);
  - imaginea folosită de fiecare tip, stabilită de aplicație, nu de **Student**;
  - interfețe cu adresă statică sau `dhcp`;
  - rute statice per dispozitiv, marcate „calculate” sau „editate de student”;
  - configurația specifică tipului: reguli de firewall și politica implicită; interval DHCP, gateway, DNS și nume DNS; rețeaua externă a NAT-ului; VLAN-uri, porturi access/trunk și interfețe L3 la switch-ul gestionat;
  - poziția opțională a fiecărui **Nod** pe hartă;
  - setarea opțională a sursei probelor de monitorizare.
- **Validarea** are două niveluri și returnează o listă structurată (nivel, dispozitiv, câmp, mesaj în română):
  - **erori**, care blochează pornirea: schemă invalidă, ID-uri duplicate, legătură spre dispozitiv necunoscut, adresă în afara subrețelei sau rezervată, IP duplicat, subrețele suprapuse, peste 20 de dispozitive, VLAN invalid, configurație de tip incompletă;
  - **avertismente**, care nu blochează: rută lipsă spre o subrețea, gateway care nu e router, subrețea inaccesibilă, firewall care blochează tot traficul, PC pe DHCP fără server DHCP pe segment.
- **Generatorul** este un modul pur: primește o topologie validă și produce configurația Docker Compose a **Laboratorului**, cu rețelele, containerele, adresele, sysctl-urile și fișierele de configurare per dispozitiv (nftables, dnsmasq, OVS, rute). Rezultatul se scrie la fiecare pornire și nu este versionat.
- **Switch-uri** (ADR 0002): un **Switch simplu** este o rețea bridge Docker pentru o singură subrețea, fără container. Un **Switch gestionat** este un container Open vSwitch, conectat la dispozitive prin legături dedicate, cu VLAN-uri, trunk-uri și interfețe L3 pentru rutarea între VLAN-uri.
- **Imagini**: o imagine de bază comună, cu uneltele de rețea, și imagini mici derivate pentru PC/router, server, firewall (nftables), DHCP/DNS (dnsmasq), NAT și switch gestionat (Open vSwitch).
- **Rute**: aplicația calculează rute statice pentru ca orice subrețea să fie accesibilă când topologia permite. Rutele editate de **Student** sunt păstrate și nu sunt recalculate peste.
- **Adrese**: editorul propune următoarea adresă liberă din subrețea; gateway-ul unui PC este propus din routerul segmentului.
- **NAT și Internet simulat**: gateway-ul NAT face masquerade spre o rețea „exterior” internă **Laboratorului**, care conține cel puțin un server public fictiv dintr-un spațiu de adrese de documentare. **Laboratorul** rămâne izolat: fără porturi publicate și fără ieșire reală spre internet.
- **Ciclul de viață**: un singur **Laborator** activ, sub proiectul Docker `netlab`. Încărcarea altei topologii o înlocuiește pe cea activă. Modificarea topologiei este permisă numai cât timp **Laboratorul** e oprit; API-ul refuză scrierea topologiei active cu un cod de conflict cât timp rulează.
- **Stocare**: topologia activă este fișierul de topologie; topologiile **Studentului** stau într-un folder local de laboratoare; **Șabloanele** livrate stau într-un folder separat, doar pentru citire. Încărcarea copiază topologia aleasă în cea activă.
- **API** (extinderea `/api/v1`), cu aceleași reguli de Host/Origin locale ca acum:
  - citirea topologiei active, cu rezultatul validării;
  - scrierea topologiei active (doar cu laboratorul oprit), care returnează erorile și avertismentele;
  - validarea unei topologii fără salvare, pentru editor;
  - listarea, citirea, salvarea și ștergerea topologiilor salvate; listarea și citirea **Șabloanelor**;
  - încărcarea unei topologii salvate sau a unui șablon ca topologie activă;
  - configurația generată a unui dispozitiv (textul nftables, dnsmasq etc.), pentru tab-ul de vizualizare;
  - starea specifică pe dispozitiv: tabela NAT, adresele DHCP alocate.
  Rutele existente (diagnostic, monitorizare, alerte, start/stop) rămân și funcționează pe orice topologie.
- **Monitorizare**: sursa implicită a probelor este primul **PC** din topologie, care poate fi schimbat în fișier; țintele sunt toate **Dispozitivele** cu adresă IP. Restul comportamentului (eșantionare la 5 s, alerte de oprire și inaccesibilitate) rămâne neschimbat.
- **Diagnostic**: ping și traceroute acceptă orice pereche de dispozitive din topologia activă. Rezultatul distinge „blocat de firewall” de „fără rută sau dispozitiv oprit”, acolo unde ieșirea comenzilor permite.
- **Interfață**: o singură hartă cu **Mod Editare** și **Mod Laborator**. Editorul are o paletă de dispozitive, desenare de legături, un panou de proprietăți cu formulare pe tip, un tab cu configurația generată (doar citire), afișarea erorilor și avertismentelor pe noduri, un diff înainte de pornire și un buton „Aranjează”. Calea pachetelor pentru animații este calculată din topologia activă.
- **Animații noi**: pachet blocat la firewall, cu culoare proprie; schimbarea adresei sursă la NAT; schimbul DHCP în patru pași la pornirea unui PC pe DHCP. VLAN-urile sunt doar colorate, fără animație.
- **Ordinea livrării**: (1) fundația: topologie liberă, validare pe două niveluri, generator, API de topologie, monitorizare și diagnostic generice, **Șablonul clasic** trecând T01–T10; (2) firewall; (3) DHCP + DNS; (4) NAT + **Internet simulat**; (5) **Switch gestionat**; (6) editorul vizual, salvare/încărcare și **Șabloane**. Aplicația funcționează după fiecare pas; până la pasul 6, topologiile se scriu de mână.
- **Împărțirea muncii**: generatorul, validarea și API-ul în backend (Gabi); editorul, harta și animațiile în interfață (Rareș).

## Decizii de testare

- **Ce înseamnă un test bun**: verifică doar comportamentul vizibil din exterior, printr-unul din seam-urile de mai jos, nu detaliile interne. Un test nu se schimbă când refactorizăm codul, ci doar când se schimbă comportamentul.
- **Seam 1, validarea topologiei** (pur, fără Docker): o topologie intră, iese topologia normalizată sau lista de erori și avertismente. Se testează fiecare regulă de eroare și de avertisment, aliasul `client`, importul YAML, limita de 20 și calculul rutelor și al adreselor propuse. Precedent: testele existente de configurație, care validează deja fișierul de topologie.
- **Seam 2, generatorul** (pur, fără Docker): o topologie validă intră, iese configurația Compose și fișierele per dispozitiv. Se testează că **Șablonul clasic** produce o configurație echivalentă cu cea de azi și că fiecare tip nou produce rețelele, adresele și configurația așteptate.
- **Seam 3, API-ul HTTP**: aplicația este creată cu un laborator de test, ca acum. Se testează citirea, scrierea și validarea topologiei, refuzul scrierii cât timp laboratorul rulează, salvarea, încărcarea, șabloanele, codurile de eroare și regulile Host/Origin. Precedent: testele API existente.
- **Seam 4, acceptanța pe laboratorul real**: T01–T10 rulează neschimbate pe **Șablonul clasic**. Fiecare dispozitiv nou are teste pe propriul șablon:
  - firewall: traficul permis trece, cel interzis e blocat și raportat ca blocat;
  - DHCP/DNS: PC-ul pe DHCP primește o adresă din interval, iar numele DNS se rezolvă;
  - NAT: un PC ajunge la serverul din **Internet simulat**, iar serverul vede adresa gateway-ului ca sursă; laboratorul nu are ieșire reală;
  - switch gestionat: dispozitivele din același VLAN comunică, cele din VLAN-uri diferite doar prin rutare L3.
  Precedent: testele de acceptanță existente și dovezile lor.
- **Interfața**: editorul se verifică manual pe lista de scenarii din dovezile de test. Teste automate pentru interfață nu intră în etapa 1.

## În afara etapei

- Rutare dinamică (OSPF, RIP), adică ideea 4; rutele rămân statice.
- Aplicarea incrementală a modificărilor pe un laborator care rulează; editarea se face doar cu laboratorul oprit.
- Mai multe laboratoare în paralel, autentificare și mod profesor/student.
- Ieșire reală spre internet.
- Export Terraform ca driver de pornire (rămâne o decizie pentru o etapă ulterioară).
- Editarea directă a configurației text a dispozitivelor; textul generat este doar afișat.
- Animații pentru DNS și pentru trunk-urile VLAN cu eticheta 802.1Q.
- Restul ideilor din `idei.md` (5–30), cu excepția **Șabloanelor** de bază de mai sus.

## Note

- Decizii și vocabular: `GLOSSARY.md`, ADR 0001 (topologia ca sursă unică, Compose generat, Terraform doar export) și ADR 0002 (modelul mixt al switch-urilor).
- Etapa a fost stabilită printr-un interviu `grill-with-docs` pe 14 decembrie 2026, cu 26 de decizii confirmate de echipă.
- Pasul 5 (switch gestionat) este cel mai riscant. Open vSwitch în containere pe Docker Desktop/WSL2 trebuie verificat devreme, printr-un prototip, înainte de a fi planificat în detaliu.
- Ideile 1–3 schimbă comportamentul interfeței construite în etapa 4 din ghid; documentația din README trebuie actualizată la fiecare pas livrat.
