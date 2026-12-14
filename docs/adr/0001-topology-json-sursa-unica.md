# topology.json este sursa unică de adevăr; Compose este generat

Topologia unui laborator se descrie într-un singur fișier JSON, `infrastructure/topology.json`, validat cu JSON Schema. Din el se generează `compose.yaml`, care nu mai este versionat în git, iar backendul și interfața citesc tot din el, fără liste de dispozitive scrise în cod. Am ales așa pentru că rețeaua era descrisă în două locuri (`topology.json` și `compose.yaml` scris de mână) și pentru că editorul vizual are nevoie de un format pe care îl poate scrie și valida singur.

## Considered Options

- **Terraform ca sursă de adevăr**: respins. Nu acoperă configurația din interiorul dispozitivelor (rute, nftables, dnsmasq, OVS) și nici metadatele hărții, iar starea lui se desincronizează când backendul oprește containere prin Docker SDK. Terraform rămâne doar un format de export.
- **YAML ca format principal**: respins. Editorul scrie fișierul automat, iar JSON se validează direct cu JSON Schema. YAML este acceptat doar la import.
- **Compose generat, dar versionat**: respins, pentru că se poate desincroniza de `topology.json`.

## Consequences

- Topologiile se modifică doar cu laboratorul oprit; nu există aplicare incrementală pe un laborator care rulează.
- Un singur laborator rulează la un moment dat, sub proiectul Docker `netlab`.
