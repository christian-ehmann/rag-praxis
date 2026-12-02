import os
import sys
import time
import chromadb
import ollama
from chromadb.config import Settings

STANDARD_MODELL = "bge-m3"

# Manche Modelle erwarten ein Präfix vor den Dokumenten (siehe Modellseite).
# Schlüssel = Modellname ohne Tag, also ohne ":0.6b" usw.
DOKUMENT_PRAEFIX = {
    "embeddinggemma": "title: none | text: ",
}

def db_pfad(modell):
    """Eigener Datenbankordner pro Modell, z. B. ./db-qwen3-embedding_0.6b"""
    return "./db-" + modell.replace(":", "_").replace("/", "_")

def praefix(modell, tabelle):
    return tabelle.get(modell.split(":")[0], "")

def zerschneiden(text):
    """Teilt das Handbuch an jeder '## '-Überschrift in Abschnitte."""
    abschnitte = []
    for teil in text.split("\n## ")[1:]:
        titel, _, inhalt = teil.partition("\n")
        abschnitte.append({"titel": titel.strip(), "text": f"{titel.strip()}\n{inhalt.strip()}"})
    return abschnitte

def indexieren(modell, abschnitte):
    texte = [a["text"] for a in abschnitte]
    eingaben = [praefix(modell, DOKUMENT_PRAEFIX) + t for t in texte]

    start = time.perf_counter()
    try:
        embeddings = ollama.embed(model=modell, input=eingaben)["embeddings"]
    except ollama.ResponseError as e:
        print(f"{modell}: Fehler ({e.error}). Modell geladen? -> ollama pull {modell}")
        return
    dauer = time.perf_counter() - start

    client = chromadb.PersistentClient(path=db_pfad(modell),
                                       settings=Settings(anonymized_telemetry=False))
    # Alte Sammlung löschen, damit veraltete Abschnitte verschwinden
    try:
        client.delete_collection("handbuch")
    except Exception:
        pass
    sammlung = client.create_collection("handbuch",
                                        metadata={"hnsw:space": "cosine", "embed_modell": modell})

    sammlung.add(
        ids=[f"abschnitt-{i}" for i in range(len(texte))],
        documents=texte,                 # Originaltext, ohne Präfix
        embeddings=embeddings,
        metadatas=[{"titel": a["titel"]} for a in abschnitte],
    )
    print(f"{modell}: {len(texte)} Abschnitte, {len(embeddings[0])} Dimensionen, "
          f"{dauer:.1f} s -> {db_pfad(modell)}")

def main():
    # Modelle als Argumente, sonst aus der Umgebungsvariable, sonst Standard
    modelle = sys.argv[1:] or [os.environ.get("EMBED_MODELL", STANDARD_MODELL)]
    with open("handbuch.md", encoding="utf-8") as f:
        abschnitte = zerschneiden(f.read())
    for modell in modelle:
        indexieren(modell, abschnitte)

if __name__ == "__main__":
    main()
