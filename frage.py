import os
import sys
import time
import chromadb
import ollama
from chromadb.config import Settings

EMBED_MODELL = os.environ.get("EMBED_MODELL", "bge-m3")
CHAT_MODELL = os.environ.get("CHAT_MODELL", "qwen3:1.7b")
DB_PFAD = "./db-" + EMBED_MODELL.replace(":", "_").replace("/", "_")
ANZAHL_TREFFER = 3

# Präfixe für die Frage, passend zu DOKUMENT_PRAEFIX in index.py.
# Schlüssel = Modellname ohne Tag.
FRAGE_PRAEFIX = {
    "embeddinggemma": "task: search result | query: ",
    "snowflake-arctic-embed2": "query: ",
    "qwen3-embedding": "Instruct: Given a question, retrieve passages that answer the question\nQuery: ",
}

SYSTEMPROMPT = """Du bist die freundliche Telefonassistenz einer Arztpraxis.
Beantworte Fragen ausschließlich mit den Informationen aus dem Abschnitt <handbuch>.
Wenn die Antwort dort nicht steht, sag ehrlich, dass du es nicht weißt, und biete einen Rückruf an.
Gib keine medizinischen Ratschläge oder Diagnosen, denn das muss ein Arzt beurteilen.
Bei Notfällen wie Brustschmerzen oder Atemnot verweise sofort auf die 112.
Antworte kurz, auf Deutsch, in ganzen Sätzen und ohne Aufzählungen, weil die Antwort vorgelesen wird."""

def suchen(frage):
    """Gibt Texte, Metadaten und Abstände der besten Abschnitte zurück (wird auch von test.py genutzt)."""
    if not os.path.isdir(DB_PFAD):
        sys.exit(f"Keine Datenbank für {EMBED_MODELL} gefunden ({DB_PFAD}). "
                 f"Zuerst: python index.py {EMBED_MODELL}")
    client = chromadb.PersistentClient(path=DB_PFAD, settings=Settings(anonymized_telemetry=False))
    sammlung = client.get_collection("handbuch")
    frage_text = FRAGE_PRAEFIX.get(EMBED_MODELL.split(":")[0], "") + frage
    frage_embedding = ollama.embed(model=EMBED_MODELL, input=[frage_text])["embeddings"][0]
    ergebnis = sammlung.query(query_embeddings=[frage_embedding], n_results=ANZAHL_TREFFER)
    return ergebnis["documents"][0], ergebnis["metadatas"][0], ergebnis["distances"][0]

def antworten(frage, zeige_quellen=True):
    print(f"\nEmbedding-Modell: {EMBED_MODELL}")
    print(f"Chat-Modell:      {CHAT_MODELL}")

    start = time.perf_counter()
    texte, metadaten, abstaende = suchen(frage)
    zeit_suche = time.perf_counter() - start

    if zeige_quellen:
        print(f"\nGefundene Abschnitte ({zeit_suche:.2f} s):")
        for meta, abstand in zip(metadaten, abstaende):
            print(f"  - {meta['titel']} (Abstand {abstand:.3f})")

    kontext = "\n\n---\n\n".join(texte)
    start = time.perf_counter()
    antwort = ollama.chat(
        model=CHAT_MODELL,
        messages=[
            {"role": "system", "content": SYSTEMPROMPT},
            {"role": "user", "content": f"<handbuch>\n{kontext}\n</handbuch>\n\nFrage des Anrufers: {frage}"},
        ],
        think=False,  # Denkmodus aus (Qwen3); bei anderen Modellen ggf. entfernen
    )
    zeit_antwort = time.perf_counter() - start

    print(f"\nZeit: Suche {zeit_suche:.2f} s | Antwort {zeit_antwort:.2f} s | "
          f"gesamt {zeit_suche + zeit_antwort:.2f} s")
    return antwort["message"]["content"]

if __name__ == "__main__":
    frage = " ".join(sys.argv[1:]) or input("Frage: ")
    print("\nAntwort:\n" + antworten(frage))
