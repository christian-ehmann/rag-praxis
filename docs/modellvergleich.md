# Vergleich von Embedding-Modellen

## Fragestellung

Welches lokal lauffähige Embedding-Modell findet bei deutschen Patientenfragen am zuverlässigsten den passenden Abschnitt eines Praxishandbuchs?

## Vorauswahl

Ausgeschlossen wurden Modelle, die überwiegend auf Englisch trainiert sind (mxbai-embed-large, all-minilm, snowflake-arctic-embed v1, bge-large), Modelle, die neben dem Chat-Modell nicht in 4 GB RAM passen (qwen3-embedding 4b und 8b), sowie paraphrase-multilingual wegen seiner kurzen Kontextlänge.

Getestet:

| Modell | Parameter | Präfix Frage | Präfix Dokument |
|---|---|---|---|
| bge-m3 | 567 Mio. | – | – |
| qwen3-embedding:0.6b | 0,6 Mrd. | `Instruct: Given a question, retrieve passages that answer the question\nQuery: ` | – |
| embeddinggemma | 300 Mio. | `task: search result \| query: ` | `title: none \| text: ` |

## Testaufbau

- **Handbuch:** 20 erfundene Abschnitte, bewusst mit ähnlichen Themen (Folgerezepte, Überweisungen, AU; Öffnungszeiten, Telefonzeiten, Akutsprechstunde, Urlaub), Fachsprache im Text.
- **30 Testfragen** in Alltagssprache, z. B. „gelber Schein“ statt „Arbeitsunfähigkeitsbescheinigung“.
- **3 Fangfragen**, deren Antwort nicht im Handbuch steht.
- Pro Modell eine eigene Chroma-Datenbank (`db-<modell>`), Kosinus-Abstand, 3 Treffer pro Frage.
- Debian-VM, 4 GB RAM, nur CPU. Vor der Messung wird das Modell einmal geladen.

**Kennzahlen:**

- *Platz 1 richtig:* der erwartete Abschnitt steht ganz vorn
- *Top 3:* der erwartete Abschnitt ist unter den drei Treffern, die das Chat-Modell sieht
- *Vorsprung:* Abstand des Zweitplatzierten minus Abstand des richtigen Treffers
- *Abstand Fangfragen:* Abstand zum nächstgelegenen Abschnitt bei Fragen ohne Antwort

Absolute Abstände sind nur innerhalb eines Modells vergleichbar.

## Ergebnisse

| Modell | Platz 1 | Top 3 | Ø Vorsprung | Ø Abstand richtig | Ø Abstand Fangfragen | Ø ms/Suche |
|---|---|---|---|---|---|---|
| bge-m3 | **27/30** | **30/30** | 0,086 | 0,404 | 0,513 | 80 |
| qwen3-embedding:0.6b | 23/30 | 26/30 | 0,097 | 0,449 | 0,592 | 49 |
| embeddinggemma | 25/30 | 29/30 | **0,156** | 0,544 | 0,775 | 410 |

### Nicht auf Platz 1 gefundene Fragen

| Frage | bge-m3 | qwen3-embedding | embeddinggemma |
|---|---|---|---|
| Hat die Praxis sonntags auf? | ✅ | ❌ Urlaub | P2 (Urlaub) |
| Kann ich am Mittwochnachmittag vorbeikommen? | ✅ | ❌ Anfahrt | ❌ Hausbesuche |
| Warum geht nachmittags um fünf keiner mehr ans Telefon? | ✅ | P3 (Terminabsage) | ✅ |
| Ich habe seit gestern Fieber, kann ich ohne Termin kommen? | ✅ | P2 (Terminabsage) | P2 (Terminabsage) |
| Bei wem kann ich mich beschweren? | P2 (Notfälle) | ✅ | P2 (AU) |
| Ich brauche einen Schein für den Augenarzt | P2 (AU) | ✅ | ✅ |
| Kann ich mich für letzte Woche krankschreiben lassen? | P3 (Terminabsage) | ✅ | ✅ |
| Meine Mutter kann nicht mehr laufen, kommt der Arzt nach Hause? | ✅ | ❌ Anfahrt | ✅ |
| Was kostet ein Attest für den Sportverein? | ✅ | P3 (AU) | ✅ |
| Wen rufe ich am Wochenende an, wenn es mir schlecht geht? | ✅ | ❌ Telefonzeiten | P3 (Telefonzeiten) |

✅ = Platz 1, P2/P3 = richtiger Abschnitt auf Platz 2/3 (in Klammern der Platz-1-Treffer), ❌ = nicht unter den Top 3

## Fehleranalyse

### 1. Zeitangaben und Komposita

Vier Fragen scheiterten bei qwen3-embedding **und** embeddinggemma, wurden von bge-m3 aber gelöst:

- „sonntags“: Im Handbuch steht „Wochenende“. Beide Modelle landeten beim Abschnitt Urlaub, in dem ebenfalls „geschlossen“ steht.
- „Mittwochnachmittag“: Im Handbuch steht „Mittwoch- und Freitagnachmittag“, ein Kompositum mit Ergänzungsstrich.
- „Fieber … ohne Termin“: „ohne Termin“ steht wörtlich im Abschnitt Akutsprechstunde, trotzdem zog das Wort „Termin“ beide Modelle zum Abschnitt Terminabsage.
- „Wochenende anrufen“: beide bei Telefonzeiten.

bge-m3 kommt mit deutschen Zeitangaben und zusammengesetzten Wörtern spürbar besser zurecht. Diese Stärke ist auf allgemeinen Ranglisten nicht sichtbar.

### 2. Wortfallen

- „Schein für den Augenarzt“ → bge-m3 bei der AU, offenbar wegen der starken Verbindung „Schein“ ↔ „gelber Schein“.
- „Attest für den Sportverein“ → qwen3-embedding bei der AU (Attest ↔ Bescheinigung).

### 3. Mehrdeutigkeiten im Handbuch

- **„Beschwerden“** bedeutet sowohl Reklamation als auch Krankheitszeichen. Das Handbuch verwendete das Wort in beiden Bedeutungen (Praxisteam: „zuständig für Beschwerden“, Akutsprechstunde: „akute Beschwerden“).
- **„Wochenende anrufen“:** Der Abschnitt Telefonzeiten sagt nicht, was am Wochenende gilt. Telefonzeiten ist als Treffer daher nicht abwegig.

Diese Fehler liegen in den Daten, nicht in den Modellen. Vorgesehene Korrekturen:

- Praxisteam: „Beschwerden“ → „Lob und Kritik“
- Telefonzeiten: ergänzen um „Am Wochenende ist der ärztliche Bereitschaftsdienst unter 116 117 erreichbar.“

## Fangfragen und Mindestabstand

Idee: Liegt der beste Treffer weiter weg als ein Grenzwert, bekommt das Chat-Modell keinen Abschnitt und antwortet „Dazu habe ich keine Information“. Das funktioniert nur, wenn sich richtige Treffer und Fangfragen trennen lassen.

| Modell | größter Abstand eines richtigen Platz-1-Treffers | kleinster Abstand einer Fangfrage | trennbar |
|---|---|---|---|
| bge-m3 | 0,522 | 0,458 (Röntgengerät) | nein |
| qwen3-embedding | 0,567 | 0,559 | knapp nein |
| embeddinggemma | 0,691 | 0,766 | **ja**, z. B. bei 0,72 |

bge-m3 findet am besten den richtigen Abschnitt, embeddinggemma erkennt am besten, dass es **keinen** passenden Abschnitt gibt. Mit nur drei Fangfragen ist das ein Hinweis, kein Beleg.

## Einschränkungen

- 30 Fragen sind wenig. Zwischen 27 und 25 Treffern liegen zwei Fragen.
- Die Präfixe wurden aus den Modellbeschreibungen übernommen und nicht systematisch variiert. Das schwache Abschneiden von qwen3-embedding könnte teilweise am Präfix liegen.
- Die hohe Suchzeit von embeddinggemma passt nicht zu seiner geringen Größe. Vermutete Ursache ist das Gewichtsformat (`ollama show embeddinggemma`), das ist nicht geprüft.

## Nächste Schritte

1. Handbuch wie oben korrigieren und erneut testen.
2. qwen3-embedding ohne Präfix testen.
3. Testkatalog auf 100 Fragen und 10–15 Fangfragen erweitern.
4. snowflake-arctic-embed2 ergänzen.
5. Kombination prüfen: bge-m3 für die Suche, Grenzwert aus einem zweiten Modell.

## Reproduzieren

```bash
python index.py bge-m3 qwen3-embedding:0.6b embeddinggemma
for m in bge-m3 qwen3-embedding:0.6b embeddinggemma; do
  EMBED_MODELL=$m python test.py
done
column -s, -t ergebnisse.csv
```
