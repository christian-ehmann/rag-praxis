import csv
import os
import time
from datetime import datetime
from frage import suchen, EMBED_MODELL, ANZAHL_TREFFER

# (Frage, erwarteter Abschnitt). Sind mehrere Abschnitte richtig: als Tupel angeben.
TESTS = [
    ("Hat die Praxis sonntags auf?", "Öffnungszeiten"),
    ("Kann ich am Mittwochnachmittag vorbeikommen?", "Öffnungszeiten"),
    ("Bis wann kann ich anrufen?", "Telefonzeiten"),
    ("Warum geht nachmittags um fünf keiner mehr ans Telefon?", "Telefonzeiten"),
    ("Ich habe seit gestern Fieber, kann ich ohne Termin kommen?", "Akutsprechstunde"),
    ("Ist Dr. Klein am Montag da?", "Ärzte"),
    ("Welcher Arzt ist Internist?", "Ärzte"),
    ("Bei wem kann ich mich beschweren?", "Praxisteam"),
    ("Kann ich online einen Termin buchen?", "Terminvereinbarung"),
    ("Ich schaffe es morgen nicht zu meinem Termin", "Terminabsage"),
    ("Ich brauche wieder meine Tabletten", "Folgerezepte"),
    ("Wann kann ich mein Rezept abholen?", "Folgerezepte"),
    ("Ich brauche einen Schein für den Augenarzt", "Überweisungen"),
    ("Ich brauche einen gelben Schein", "Arbeitsunfähigkeitsbescheinigung"),
    ("Wie bekommt mein Chef die Krankmeldung?", "Arbeitsunfähigkeitsbescheinigung"),
    ("Kann ich mich für letzte Woche krankschreiben lassen?", "Arbeitsunfähigkeitsbescheinigung"),
    ("Muss ich zur Blutabnahme nüchtern kommen?", "Laboruntersuchungen und Befunde"),
    ("Können Sie mir meine Blutwerte am Telefon sagen?", "Laboruntersuchungen und Befunde"),
    ("Wann kann ich mich gegen Grippe impfen lassen?", "Impfungen"),
    ("Muss ich meinen Impfpass mitbringen?", "Impfungen"),
    ("Wie oft zahlt die Kasse den Gesundheitscheck?", "Vorsorge und Check-up"),
    ("Meine Mutter kann nicht mehr laufen, kommt der Arzt nach Hause?", "Hausbesuche"),
    ("Was kostet ein Attest für den Sportverein?", "Privatpatienten und Selbstzahlerleistungen"),
    ("Ich bin neu hergezogen, was muss ich zum ersten Termin mitbringen?", "Erster Besuch"),
    ("Wo kann ich parken?", "Anfahrt"),
    ("Welcher Bus fährt zur Praxis?", "Anfahrt"),
    ("Gibt es einen Aufzug?", "Barrierefreiheit"),
    ("Wer vertritt die Praxis über Weihnachten?", "Urlaub"),
    ("Mein Mann hat starke Brustschmerzen", "Notfälle"),
    ("Wen rufe ich am Wochenende an, wenn es mir schlecht geht?", ("Notfälle", "Öffnungszeiten")),
]

# Fragen, deren Antwort NICHT im Handbuch steht. Hier gibt es keinen richtigen Treffer,
# interessant ist nur, wie groß der Abstand zum besten Abschnitt ist.
FANGFRAGEN = [
    "Behandeln Sie auch Katzen?",
    "Haben Sie ein Röntgengerät?",
    "Wie ist das WLAN-Passwort im Wartezimmer?",
]

ERGEBNIS_DATEI = "ergebnisse.csv"

def pruefen(frage, erwartet):
    if isinstance(erwartet, str):
        erwartet = (erwartet,)
    start = time.perf_counter()
    _, metadaten, abstaende = suchen(frage)
    dauer = time.perf_counter() - start
    titel = [m["titel"] for m in metadaten]
    rang = next((i + 1 for i, t in enumerate(titel) if t in erwartet), None)
    # Vorsprung: wie weit der richtige Treffer vor dem Zweitplatzierten liegt
    vorsprung = abstaende[1] - abstaende[0] if rang == 1 and len(abstaende) > 1 else None
    return titel, abstaende, rang, vorsprung, dauer

def main():
    print(f"Embedding-Modell: {EMBED_MODELL}\n")
    suchen("Aufwärmen")  # Modell vorab laden, damit die erste Messung fair ist

    platz1 = top_n = 0
    vorspruenge, zeiten, beste_abstaende = [], [], []

    for frage, erwartet in TESTS:
        titel, abstaende, rang, vorsprung, dauer = pruefen(frage, erwartet)
        zeiten.append(dauer)
        if rang == 1:
            platz1 += 1
            status = "OK  "
            vorspruenge.append(vorsprung)
            beste_abstaende.append(abstaende[0])
        elif rang:
            status = f"P{rang}  "
        else:
            status = "FEHL"
        if rang:
            top_n += 1
        erwartet_text = erwartet if isinstance(erwartet, str) else " / ".join(erwartet)
        print(f"{status} | {frage}\n       -> {titel[0]} ({abstaende[0]:.3f})"
              + ("" if rang == 1 else f"   erwartet: {erwartet_text}"))

    print("\nFangfragen (Antwort steht nicht im Handbuch):")
    fang_abstaende = []
    for frage in FANGFRAGEN:
        _, metadaten, abstaende = suchen(frage)
        fang_abstaende.append(abstaende[0])
        print(f"     | {frage}\n       -> {metadaten[0]['titel']} ({abstaende[0]:.3f})")

    n = len(TESTS)
    schnitt = lambda werte: sum(werte) / len(werte) if werte else 0
    print("\n" + "=" * 60)
    print(f"Modell:                  {EMBED_MODELL}")
    print(f"Platz 1 richtig:         {platz1} von {n} ({platz1 / n:.0%})")
    print(f"Unter den Top {ANZAHL_TREFFER}:          {top_n} von {n} ({top_n / n:.0%})")
    print(f"Ø Vorsprung:             {schnitt(vorspruenge):.3f}")
    print(f"Ø Abstand richtige:      {schnitt(beste_abstaende):.3f}")
    print(f"Ø Abstand Fangfragen:    {schnitt(fang_abstaende):.3f}")
    print(f"Ø Zeit pro Suche:        {schnitt(zeiten) * 1000:.0f} ms")

    neu = not os.path.exists(ERGEBNIS_DATEI)
    with open(ERGEBNIS_DATEI, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if neu:
            w.writerow(["datum", "modell", "platz1", "top_n", "anzahl", "vorsprung",
                        "abstand_richtig", "abstand_fang", "ms_pro_suche"])
        w.writerow([datetime.now().strftime("%Y-%m-%d %H:%M"), EMBED_MODELL, platz1, top_n, n,
                    f"{schnitt(vorspruenge):.3f}", f"{schnitt(beste_abstaende):.3f}",
                    f"{schnitt(fang_abstaende):.3f}", f"{schnitt(zeiten) * 1000:.0f}"])
    print(f"\nErgebnis angehängt an {ERGEBNIS_DATEI}")

if __name__ == "__main__":
    main()
