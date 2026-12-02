# Aufbau der VM

Das Projekt läuft in einer minimalen Debian-VM unter [UTM](https://mac.getutm.app) auf einem MacBook M2 mit Apple-Chip. Auf dem Mac selbst wird nichts installiert.

## VM anlegen

| Einstellung | Wert                                                            | Begründung                                                                       |
| ----------- | --------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| Modus       | **Virtualisieren**, QEMU-Backend (nicht „Apple Virtualization“) | Bridged-Netzwerk zuverlässig, qcow2-Platte wächst nur mit dem Inhalt             |
| Abbild      | Debian 13 **arm64 netinst**                                     | ARM64 = native Ausführung statt Emulation                                        |
| RAM         | 4 GB                                                            | Host hat 8 GB                                                                    |
| CPU         | 2–4 Kerne                                                       |                                                                                  |
| Platte      | 30 GB                                                           | qcow2 belegt auf dem Host nur den tatsächlich genutzten Platz                    |
| Netzwerk    | **Bridged**                                                     | eigene IP im Heimnetz, damit der Verkehr der VM im Pi-hole getrennt sichtbar ist |

### Abbild prüfen

Prüfsumme vergleichen:

```bash
shasum -a 256 debian-*-arm64-netinst.iso
# mit dem Eintrag in SHA256SUMS vergleichen
```

Zusätzlich lässt sich prüfen, ob die Prüfsummendatei wirklich von Debian stammt:

```bash
gpg --keyserver keyring.debian.org --recv-keys <Fingerabdruck von debian.org/CD/verify>
gpg --verify SHA256SUMS.sign SHA256SUMS
```

## Debian installieren

- Sprache **English**, Standort **Germany**, Locale `en_US.UTF-8`, Tastatur **German**
- Hostname `rag-lab`, Domain leer
- **Root-Passwort leer lassen** → root wird gesperrt, der Benutzer erhält sudo-Rechte
- Partitionierung: **Guided – use entire disk and set up LVM**, alles in einer Partition (erleichtert späteres Vergrößern)
- Softwareauswahl: nur **SSH server** und **standard system utilities**, kein Desktop

## Netzwerk: feste IP statt DHCP-Reservierung

Bei Bridged-Netzwerk ersetzt macOS die in UTM konfigurierte MAC-Adresse der VM nach außen durch eine eigene. Eine Adressreservierung im Router über die MAC-Adresse ist damit unzuverlässig. Lösung: statische IP direkt in Debian, außerhalb des DHCP-Bereichs des Routers.

`/etc/network/interfaces`:

```
allow-hotplug enp0s1
iface enp0s1 inet static
  address 192.168.178.210/24
  gateway 192.168.178.1

iface enp0s1 inet6 auto
```

DNS in `/etc/resolv.conf` auf den Pi-hole setzen.

## Zugang vom Mac

`~/.ssh/config` auf dem Mac:

```
Host *
  UseKeychain yes
  AddKeysToAgent yes
  IdentityFile ~/.ssh/id_ed25519

Host rag-lab
  HostName 192.168.178.210
  User <benutzername>
```

VM vom Terminal aus starten und herunterfahren:

```bash
/Applications/UTM.app/Contents/MacOS/utmctl start "rag-lab"
ssh -t rag-lab sudo poweroff
```

Absicherung der VM: siehe [sicherheit.md](sicherheit.md).

## Ollama

Das Installationsskript **vor dem Ausführen lesen**:

```bash
sudo apt install curl
curl -fsSL https://ollama.com/install.sh -o ollama-install.sh
less ollama-install.sh
sh ollama-install.sh
```

Das Skript legt einen Systembenutzer `ollama` und einen systemd-Dienst an und prüft auf Nvidia- und AMD-Grafikkarten. In der VM gibt es keine GPU: UTM virtualisiert nur die CPU, die Grafikeinheit des Macs ist für die VM nicht nutzbar. Ollama rechnet deshalb auf der CPU.

Prüfen, dass Ollama nur lokal lauscht:

```bash
sudo ss -tulpn | grep 11434     # erwartet: 127.0.0.1:11434
```

Modelle laden:

```bash
ollama pull bge-m3
ollama pull qwen3:1.7b
ollama list
```

Die Modelle liegen unter `/usr/share/ollama/.ollama/models/` (Manifeste und Blobs, die großen Blobs sind GGUF-Dateien).

## Python-Umgebung

```bash
sudo apt install python3-venv python3-pip
cd ~/rag-praxis
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Speicher im Blick behalten

```bash
df -h /
du -sh /usr/share/ollama/.ollama/models ~/rag-praxis/.venv ~/rag-praxis/db-*
free -h
ollama ps        # aktuell geladene Modelle
```

Der Host-Mac sieht von der VM nur einen Prozess mit fester Speichergröße. Ob Ollama Modelle lädt oder entlädt, ist nur innerhalb der VM sichtbar.
