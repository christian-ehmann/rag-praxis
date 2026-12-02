# Chroma von innen

Was speichert Chroma eigentlich auf der Platte? Eine Analyse der Datenbankdateien mit Bordmitteln (`sqlite3`, `od`). Die Befunde beziehen sich auf die im Projekt installierte Chroma-Version (`pip show chromadb`) und können in anderen Versionen abweichen.

## Aufbau des Datenbankordners

```
db-bge-m3/
├── chroma.sqlite3                          # SQLite-Datenbank
└── d8ffd867-6d22-499a-8b4d-cb89a402239b/   # HNSW-Suchindex
    ├── header.bin
    ├── data_level0.bin
    ├── length.bin
    └── link_lists.bin
```

Der Ordnername ist eine **UUID Version 4** (zufällig erzeugt, erkennbar an der `4` am Anfang der dritten Gruppe). Sie bezeichnet ein *Segment*, nicht die Sammlung. Die Zuordnung steht in SQLite:

```bash
sqlite3 chroma.sqlite3 "SELECT id, name FROM collections;"
sqlite3 chroma.sqlite3 "SELECT id, type, scope, collection FROM segments;"
```

## SQLite: Texte, Metadaten und Protokoll

Die ganze relationale Datenbank liegt in einer Datei. SQLite ist kein Server, sondern eine Bibliothek, die direkt in Chroma läuft. Die Datei ist in Seiten fester Größe eingeteilt, Tabellen und Indizes sind B-Bäume aus solchen Seiten.

```bash
head -c 16 chroma.sqlite3; echo     # "SQLite format 3"
sqlite3 chroma.sqlite3 ".tables"
sqlite3 chroma.sqlite3 "SELECT id, key, substr(string_value,1,60) FROM embedding_metadata;"
sqlite3 chroma.sqlite3 "SELECT id, length(vector) FROM embeddings_queue;"
```

Die Tabelle `embeddings_queue` enthält ein Protokoll aller Schreibvorgänge inklusive der Vektoren. Bei bge-m3 ist jeder Vektor **4.096 Byte** lang: 1.024 Zahlen à 4 Byte (float32).

## Der HNSW-Index

HNSW (*Hierarchical Navigable Small World*) ist eine Graphstruktur für die schnelle Suche nach nächsten Nachbarn. Jeder Eintrag kennt eine Liste ähnlicher Einträge, die Suche springt jeweils zum Nachbarn, der näher an der Frage liegt. Für große Datenmengen gibt es mehrere Ebenen: oben wenige Einträge mit langen Sprüngen, unten alle Einträge mit kurzen. Wer in welche Ebene kommt, wird beim Einfügen ausgewürfelt.

Chroma nutzt dafür eine eigene Variante von [hnswlib](https://github.com/nmslib/hnswlib).

### header.bin entschlüsselt

```bash
od -A d -t x1 header.bin
```

```
0000000 01 00 00 00 00 00 00 00 00 00 00 00 64 00 00 00
0000016 00 00 00 00 00 00 00 00 00 00 00 00 8c 10 00 00
0000032 00 00 00 00 84 10 00 00 00 00 00 00 84 00 00 00
0000048 00 00 00 00 ff ff ff ff ff ff ff ff 10 00 00 00
0000064 00 00 00 00 20 00 00 00 00 00 00 00 10 00 00 00
0000080 00 00 00 00 fe 82 2b 65 47 15 d7 3f 64 00 00 00
0000096 00 00 00 00
```

Abgeglichen mit `saveIndex()` in hnswlib (`hnswalg.h`). Gegenüber hnswlib stehen bei Chroma 4 zusätzliche Bytes am Anfang, alle Felder sind um 4 verschoben. Zahlen sind Little Endian gespeichert, `8c 10` bedeutet also `0x108c` = 4236.

| Byte | Feld | Wert | Bedeutung |
|---|---|---|---|
| 0 | (Chroma-Zusatz) | 1 | vermutlich Formatversion |
| 4 | offsetLevel0 | 0 | |
| 12 | max_elements | 100 | reservierte Plätze |
| 20 | cur_element_count | **0** | belegte Plätze |
| 28 | size_data_per_element | 4236 | Bytes pro Eintrag |
| 36 | label_offset | 4228 | Position des Labels im Eintrag |
| 44 | offsetData | 132 | Position des Vektors im Eintrag |
| 52 | maxlevel | −1 | oberste Ebene (keine) |
| 56 | enterpoint_node | 0xffffffff | Einstiegspunkt (keiner) |
| 60 | maxM | 16 | Nachbarn auf oberen Ebenen |
| 68 | maxM0 | 32 | Nachbarn auf Ebene 0 |
| 76 | M | 16 | |
| 84 | mult | 0,3607 | = 1 / ln(16), steuert das Auswürfeln der Ebenen |
| 92 | ef_construction | 100 | Suchtiefe beim Einfügen |

```bash
od -A d -t u8 -j 4  -N 48 header.bin
od -A d -t d4 -j 52 -N 8  header.bin
od -A d -t u8 -j 60 -N 24 header.bin
od -A d -t f8 -j 84 -N 8  header.bin
```

### Befund: Der Index ist leer

`cur_element_count = 0`, `maxlevel = −1`, kein Einstiegspunkt. Bei einer Sammlung mit wenigen Einträgen schreibt Chroma die Vektoren nur ins SQLite-Protokoll und baut den HNSW-Index (vermutlich ab einer Batch-Größe um 100 Einträge) noch nicht auf. Die Suche vergleicht die Frage dann direkt mit allen Einträgen, also ein exakter Vergleich ohne Graph.

### data_level0.bin

Aufbau eines Eintrags (aus dem Header):

| Bytes | Inhalt |
|---|---|
| 0–131 | Nachbarliste: 4 Byte Anzahl + 32 × 4 Byte Nachbarnummern |
| 132–4227 | Vektor: 1.024 × float32 |
| 4228–4235 | Label: Verbindung zur ID in SQLite |

Die interne Nummer eines Eintrags ist seine Position: Eintrag *n* beginnt bei Byte *n* × 4236. Es muss also nichts gesucht werden.

Die Datei ist 100 × 4236 = 423.600 Byte groß, obwohl kein Platz belegt ist: Chroma reserviert den Platz im Voraus.

```bash
od -A d -t u4 -N 16 data_level0.bin                  # Nachbarliste von Eintrag 0
od -A d -t f4 -j 132 -N 32 data_level0.bin           # erste 8 Zahlen des Vektors
od -A d -t u8 -j 4228 -N 8 data_level0.bin           # Label
```

### link_lists.bin

0 Byte. Hier stünden die Verbindungen der oberen Ebenen, bei leerem Index gibt es keine.

### length.bin: alte Speicherinhalte

`length.bin` hat 400 Byte, also 100 × 4 Byte, je ein Wert pro Platz für die Größe der Verbindungsliste in den oberen Ebenen. Erwartet waren Nullen. Tatsächlich enthält die Datei Daten:

```bash
od -A d -t x8 length.bin | head -5
```

```
0000000 0000ffff74000620 0000ffff74000620
0000016 0000ffff740027f0 0000ffff740027f0
0000032 0000000000000000 0000000000000004
0000048 0000000000000001 000000002ff1d680
0000064 000000002ff1d700 8000000000000000
```

Die Werte der Form `0000ffff74……` sehen aus wie Speicheradressen eines Prozesses auf ARM64-Linux. Die identischen Paare passen zu den `fd`/`bk`-Zeigern, die die glibc-Speicherverwaltung in freigegebene Speicherblöcke schreibt.

**Interpretation:** Der Speicherbereich für diese Daten wurde vor dem Schreiben nicht genullt und enthielt noch Reste einer früheren Nutzung, die so auf die Platte gelangten. Für die Funktion ist das harmlos, da laut Header kein Platz belegt ist und Chroma die Werte nicht liest. Aus Sicherheitssicht ist es ein **kleines Informationsleck**: Solche Adressen können den Zufall von ASLR verraten. Hier ist das ohne praktische Bedeutung, weil die Datei lokal liegt und der Prozess längst beendet ist.

## Warum binär?

- **Platz:** Ein float32 braucht immer 4 Byte, als Text wären es oft 10 Zeichen und mehr.
- **Tempo:** Der Prozessor rechnet direkt mit den Bytes, die Datei kann in den Speicher eingeblendet werden.
- **Feste Größe:** Jeder Eintrag ist gleich lang, seine Position lässt sich berechnen.
- **Genauigkeit:** keine Rundung beim Umwandeln in Text.
