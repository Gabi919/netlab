# Switch-urile simple sunt rețele Docker, cele gestionate sunt containere Open vSwitch

Un switch simplu rămâne o rețea bridge Docker: un segment L2 care corespunde unei singure subrețele și nu are container propriu. Un switch gestionat (VLAN-uri, trunk-uri, rutare L3) este un container Open vSwitch, deci are configurație proprie și apare ca dispozitiv inspectabil. Am păstrat bridge-ul pentru cazul simplu fiindcă pornește instant și e suficient pentru majoritatea topologiilor de studenți, iar OVS doar acolo unde VLAN-urile cer un switch real.

## Considered Options

- **Toate switch-urile în Open vSwitch**: mai realist (tabele MAC, STP), dar mai lent la pornire și mai greu pe laptopurile studenților.
- **Doar bridge Docker, VLAN-uri ca rețele separate**: fără trunk-uri și fără switch L3 real, deci VLAN-urile ar fi fost doar simulate.
