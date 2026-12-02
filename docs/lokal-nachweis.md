# Nachweis: Keine Daten verlassen die VM

„Läuft lokal“ ist schnell behauptet. Hier wird es geprüft.

## Was einmalig aus dem Internet geladen wird

| Was | Quelle |
|---|---|
| Debian-Pakete | Debian-Spiegelserver |
| Ollama | ollama.com |
| Modelle | Ollama-Bibliothek |
| Python-Pakete | PyPI |

Danach braucht das Projekt kein Internet mehr.

## Mögliche Abflüsse und Gegenmaßnahmen

| Möglicher Abfluss | Gegenmaßnahme |
|---|---|
| Antworten über eine Cloud-API | lokales Chat-Modell über Ollama, kein API-Schlüssel |
| Ollama-Cloud-Modelle | nur Modelle ohne `cloud` im Namen |
| Chroma-Telemetrie | `Settings(anonymized_telemetry=False)` in `index.py` und `frage.py` |
| Ollama von außen erreichbar | lauscht nur auf `127.0.0.1:11434` |

## Prüfung 1: Pi-hole

Die VM hat eine eigene IP im Heimnetz (Bridged-Netzwerk) und nutzt den Pi-hole als DNS-Server. Während `index.py`, `frage.py` und `test.py` laufen, darf im Abfrageprotokoll des Pi-hole **keine** Anfrage von der IP der VM auftauchen.

## Prüfung 2: Offene Verbindungen

In einem zweiten SSH-Fenster, während eine Frage läuft:

```bash
sudo ss -tnp
```

Erwartet sind nur die eigene SSH-Verbindung und Verbindungen zu `127.0.0.1:11434` (Ollama).

## Prüfung 3: Netzwerk trennen

Der härteste Test: In UTM die Netzwerkverbindung der VM trennen und über die UTM-Konsole eine Frage stellen.

```bash
cd ~/rag-praxis && source .venv/bin/activate
python frage.py "Wo kann ich parken?"
```

Kommt eine Antwort, ist das System nachweislich unabhängig vom Internet.

## Hinweis

Diese Prüfungen zeigen, dass das Projekt im getesteten Zustand keine Daten nach außen sendet. Bei Updates von Ollama, Chroma oder anderen Paketen sollten sie wiederholt werden.
