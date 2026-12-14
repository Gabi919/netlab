# NetLab

Laborator de rețea care rulează local în containere și îl face vizibil: dispozitive, drumul pachetelor și monitorizarea lor. Publicul principal sunt studenții care învață rețelistică.

## Limbaj

**Topologie**:
Descrierea completă a unei rețele de laborator: **Dispozitive**, legături și subrețele, păstrată într-un singur fișier care este sursa unică de adevăr.
_Evită_: manifest, configurație, schemă

**Laborator**:
O **Topologie** pornită, ale cărei **Dispozitive** rulează efectiv.
_Evită_: mediu, instanță, simulare

**Dispozitiv**:
Orice element al unei **Topologii** care participă la rețea: PC, switch, router, server, firewall, server DHCP sau DNS, gateway NAT.
_Evită_: nod (pentru element de rețea), host, mașină

**PC**:
Un **Dispozitiv** de capăt folosit de **Student** pentru a genera trafic.
_Evită_: client, stație

**Nod**:
Reprezentarea unui **Dispozitiv** pe harta din interfață.
_Evită_: dispozitiv (când e vorba de desen)

**Switch simplu**:
Un segment L2 la care se conectează **Dispozitivele** aceleiași subrețele; nu are configurație proprie.
_Evită_: bridge, hub

**Switch gestionat**:
Un switch cu VLAN-uri, trunk-uri sau rutare L3, care are configurație proprie și poate fi inspectat ca un **Dispozitiv**.
_Evită_: switch OVS, switch L3 (când e vorba de tip, nu de funcție)

**Șablon**:
O **Topologie** livrată cu aplicația, din care **Studentul** pornește; **Șablonul clasic** este rețeaua inițială NetLab (PC1, PC2, R1, SRV1).
_Evită_: exemplu, preset

**Mod Editare**:
Starea hărții în care **Studentul** modifică **Topologia**; e disponibil doar cât timp **Laboratorul** este oprit.
_Evită_: designer, builder

**Mod Laborator**:
Starea hărții în care **Laboratorul** rulează și **Studentul** trimite trafic și urmărește monitorizarea.
_Evită_: mod live, mod rulare

**Internet simulat**:
Rețeaua din afara gateway-ului NAT, aflată tot în interiorul **Laboratorului**, cu servere publice fictive.
_Evită_: internet, WAN (când e vorba de rețeaua reală)

**Student**:
Utilizatorul principal, care folosește **Laboratorul** pentru a învăța cum funcționează o rețea.
_Evită_: user, client
