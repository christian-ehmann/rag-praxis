# rag-praxis

**Lokales RAG-System für Arztpraxen: beantwortet Patientenfragen aus einem Praxishandbuch, ohne dass Daten das Haus verlassen.**

Ein Lern- und Demonstrationsprojekt: Fragen wie *„Ich brauche einen gelben Schein“* werden über semantische Suche dem passenden Abschnitt eines Praxishandbuchs zugeordnet und von einem kleinen Sprachmodell als kurze, vorlesbare Antwort formuliert. Alles läuft in einer abgeschotteten Debian-VM, ohne Cloud-Dienste und ohne API-Schlüssel.

## Warum lokal?

Schon eine Frage wie *„Ich brauche mein Blutdruckmittel“* ist ein Gesundheitsdatum. Für Arztpraxen ist es deshalb ein starkes Argument, wenn weder Fragen noch Praxisdokumente an externe Dienste gehen. Dieses Projekt zeigt, dass das mit kleinen offenen Modellen auf normaler Hardware funktioniert, und **weist nach**, dass tatsächlich keine Daten die VM verlassen.

## Architektur

```mermaid
flowchart LR
    F[Frage] --> E[Embedding-Modell<br/>bge-m3]
    H[handbuch.md] -->|index.py| E
    E --> C[(Chroma<br/>Vektordatenbank)]
    C -->|3 passendste Abschnitte| L[Chat-Modell<br/>qwen3:1.7b]
    F --> L
    L --> A[Antwort]
    subgraph VM [Debian-VM · nur lokal]
        E
        C
        L
    end
```

| Baustein       | Aufgabe                                                                                                                                                     |
| -------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Ollama**     | stellt beide Modelle lokal als Dienst bereit (nur auf `127.0.0.1`)                                                                                          |
| **bge-m3**     | übersetzt Abschnitte und Fragen in Vektoren (Bedeutung als Zahlen). Dieses Embedding Modell wird mit `embeddinggemma` und `qwen2-embedding_0.6b` verglichen |
| **Chroma**     | speichert die Vektoren und findet die ähnlichsten Abschnitte                                                                                                |
| **qwen3:1.7b** | formuliert aus den gefundenen Abschnitten eine Antwort                                                                                                      |

## Demo

![Demo: Frage im Terminal](docs/img/demo.gif)


```
$ python frage.py "Ich brauche einen gelben Schein"

Embedding-Modell: bge-m3
Chat-Modell:      qwen3:1.7b

Gefundene Abschnitte (0.08 s):
  - Arbeitsunfähigkeitsbescheinigung (Abstand 0.426)
  - ...

Antwort:
Eine Arbeitsunfähigkeitsbescheinigung stellen wir nach einer persönlichen
Vorstellung in der Praxis aus. Sie wird elektronisch an Ihre Krankenkasse
übermittelt, Ihr Arbeitgeber ruft sie dort ab.
```

## Schnellstart

Voraussetzung: Linux mit Python 3 und [Ollama](https://ollama.com).

```bash
ollama pull bge-m3
ollama pull qwen3:1.7b

git clone git@github.com:<benutzername>/rag-praxis.git
cd rag-praxis
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

python index.py                                    # Handbuch einlesen
python frage.py "Wo kann ich parken?"              # Frage stellen
python test.py                                     # Testkatalog ausführen
```

Andere Embedding-Modelle vergleichen:

```bash
python index.py bge-m3 qwen3-embedding:0.6b embeddinggemma
for m in bge-m3 qwen3-embedding:0.6b embeddinggemma; do
  EMBED_MODELL=$m python test.py
done
column -s, -t ergebnisse.csv
```

## Ergebnisse: Vergleich von Embedding-Modellen

Testaufbau: Handbuch mit 20 Abschnitten, 30 Testfragen in Alltagssprache, 3 Fangfragen ohne Antwort im Handbuch. Debian-VM, 4 GB RAM, nur CPU.

| Modell | Platz 1 richtig | In den Top 3 | Ø Zeit pro Suche |
|---|---|---|---|
| **bge-m3** | **27/30 (90 %)** | **30/30 (100 %)** | 80 ms |
| embeddinggemma | 25/30 (83 %) | 29/30 (97 %) | 410 ms |
| qwen3-embedding:0.6b | 23/30 (77 %) | 26/30 (87 %) | 49 ms |

**Fazit:** bge-m3 findet am zuverlässigsten den richtigen Abschnitt. embeddinggemma trennt dafür am klarsten zwischen beantwortbaren Fragen und Fangfragen, was für einen ehrlichen „Dazu habe ich keine Information“-Fallback wertvoll wäre. Ein klares „bestes Modell“ gibt es nicht, sondern einen Tausch.

→ Ausführlich: [docs/modellvergleich.md](docs/modellvergleich.md)

## Erkenntnisse in Kürze

- **Deutsche Zeitangaben und Komposita sind eine echte Hürde.** „sonntags“ und „Mittwochnachmittag“ fanden zwei der drei Modelle nicht, weil im Handbuch „Wochenende“ und „Mittwoch- und Freitagnachmittag“ steht. Nur bge-m3 löste beides.
- **Nicht jeder Fehler ist ein Modellfehler.** „Beschwerden“ bedeutet im Deutschen sowohl Reklamation als auch Krankheitszeichen und stand im Handbuch in beiden Bedeutungen. Testfehler deckten so Lücken in den Daten auf.
- **Ein Mindestabstand gegen Fangfragen funktioniert nicht mit jedem Modell.** Bei bge-m3 lag eine Fangfrage näher als manche richtige Frage, bei embeddinggemma ließen sich beide Gruppen sauber trennen.
- **Chroma bis auf die Bytes analysiert.** Dabei unter anderem gezeigt, dass der HNSW-Suchindex bei kleinen Sammlungen leer bleibt und die Suche dann alle Einträge vergleicht. → [docs/chroma-intern.md](docs/chroma-intern.md)
- **„Lokal“ nicht nur behauptet, sondern geprüft:** per Pi-hole, `ss` und getrenntem Netzwerk. → [docs/lokal-nachweis.md](docs/lokal-nachweis.md)

## Grenzen

- Kleines, erfundenes Handbuch und nur 30 Testfragen. Unterschiede von zwei, drei Treffern können Zufall sein.
- Das Chat-Modell mit 1,7 Mrd. Parametern formuliert teils holpriges Deutsch und braucht auf der CPU mehrere Sekunden pro Antwort, für einen Telefonassistenten in Echtzeit zu langsam.
- Kein Gesprächsverlauf: Rückfragen wie „Und am Dienstag?“ werden nicht verstanden.
- Die Präfixe für qwen3-embedding und embeddinggemma sind nach den Modellbeschreibungen gewählt, aber nicht systematisch optimiert.

## Dokumentation

| Dokument | Inhalt |
|---|---|
| [setup-vm.md](docs/setup-vm.md) | Aufbau der Debian-VM unter UTM, Netzwerk, Ollama, Python-Umgebung |
| [sicherheit.md](docs/sicherheit.md) | SSH-Härtung, Firewall und Angriffstests gegen die eigene VM |
| [modellvergleich.md](docs/modellvergleich.md) | Testaufbau, alle Einzelergebnisse, Fehleranalyse |
| [chroma-intern.md](docs/chroma-intern.md) | SQLite und HNSW-Index Byte für Byte |
| [lokal-nachweis.md](docs/lokal-nachweis.md) | Nachweis, dass keine Daten die VM verlassen |

## Projektstruktur

```
rag-praxis/
├── handbuch.md        # erfundenes Praxishandbuch (20 Abschnitte)
├── index.py           # Handbuch zerschneiden, Embeddings berechnen, in Chroma speichern
├── frage.py           # Suche + Antwort durch das Chat-Modell
├── test.py            # Testkatalog mit Trefferquote, Vorsprung und Zeitmessung
├── requirements.txt
└── docs/
```

Alle Daten im Handbuch sind frei erfunden.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
