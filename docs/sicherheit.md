# Sicherheit

Durch das Bridged-Netzwerk steht die VM wie ein eigener Rechner im Heimnetz und ist für alle Geräte dort erreichbar. Sie wird deshalb selbst abgesichert, und jede Maßnahme wird anschließend praktisch getestet.

## Maßnahmen

### SSH nur mit Schlüssel

Schlüsselpaar auf dem Mac erzeugen, mit Passphrase:

```bash
ssh-keygen -t ed25519
ssh-copy-id rag-lab
```

Beim ersten Verbinden den Host-Key-Fingerabdruck über die UTM-Konsole gegenprüfen:

```bash
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

Danach SSH in der VM härten, in einer eigenen Datei statt in der Hauptkonfiguration:

`/etc/ssh/sshd_config.d/10-hardening.conf`

```
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
AllowUsers <benutzername>
```

```bash
sudo sshd -t && sudo systemctl restart ssh
```

Die laufende Sitzung dabei offen lassen und in einem zweiten Fenster testen, ob die Anmeldung noch klappt.

### Firewall

```bash
sudo apt install ufw
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from 192.168.178.0/24 to any port 22 proto tcp
sudo ufw enable
```

### Automatische Sicherheitsupdates

```bash
sudo apt install unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades
```

### Minimale Angriffsfläche

- keine Desktop-Umgebung, nur die nötigsten Pakete
- kein avahi: Der Name `rag-lab` wird über den lokalen DNS aufgelöst bzw. über die SSH-Config
- Ollama lauscht nur auf `127.0.0.1:11434`
- Chroma mit `anonymized_telemetry=False`
- keine API-Schlüssel im Projekt

## Prüfen der Konfiguration

```bash
sudo sshd -T | grep -Ei 'passwordauth|kbdinteractive|permitroot|allowusers|pubkey'
sudo ufw status verbose
sudo ss -tulpn                                # nur sshd sollte von außen erreichbar sein
sudo unattended-upgrade --dry-run --debug
```

## Angriffstests

Durchgeführt aus einer zweiten VM (Parrot OS) im selben Netz, gegen das eigene System.

| Test | Befehl | Erwartet | Ergebnis |
|---|---|---|---|
| Passwort-Anmeldung erzwingen | `ssh -o PubkeyAuthentication=no -o PreferredAuthentications=password <benutzername>@rag-lab` | `Permission denied (publickey)` ohne Passwortabfrage | ✅ |
| Anmeldung als root | `ssh root@rag-lab` | abgelehnt | ✅ |
| Unbekannter Benutzer | `ssh admin@rag-lab` | abgelehnt (`AllowUsers`) | ✅ |
| Brute Force | `hydra -l <benutzername> -P rockyou.txt ssh://rag-lab -t 4` | Abbruch, Passwort-Anmeldung nicht unterstützt | ✅ |
| Firewall gegen laufenden Dienst | in der VM `python3 -m http.server 8080`, von außen `curl --max-time 5 http://rag-lab:8080` | Zeitüberschreitung, lokal erreichbar | ✅ |
| Portscan | `nmap -p- rag-lab` | nur 22/tcp offen | ✅ |

Der Firewall-Test ist besonders aussagekräftig: Der Testserver lauscht auf allen Schnittstellen (`0.0.0.0`) und ist innerhalb der VM mit `wget -qO- localhost:8080` erreichbar, von außen dagegen nicht.

## Weiterführend

- `sudo lynis audit system` liefert einen Härtungsindex und weitere Vorschläge.
- `ssh-audit rag-lab` prüft die angebotenen Verschlüsselungsverfahren.
- Beim Klonen der VM die Host-Keys im Klon neu erzeugen:

  ```bash
  sudo rm /etc/ssh/ssh_host_*
  sudo dpkg-reconfigure openssh-server
  ```
