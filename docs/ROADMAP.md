# Roadmap & Entscheidungsvorlage

*Für die Geschäftsführung. Was das System heute kann, was es kostet, welche Risiken es gibt und was als Nächstes sinnvoll ist.*

## Kurzfassung

- **Problem:** Kundenanfragen kommen über mehrere Kanäle, werden von Hand gelesen, sortiert und weitergeleitet. Dringende Störungen können zwischen Rechnungsfragen untergehen.
- **Lösung:** Ein selbst betriebenes System liest jede Anfrage, bewertet die Dringlichkeit, leitet weiter und schreibt einen Antwortentwurf. Kritische Fälle lösen sofort eine Chat-Nachricht aus.
- **Aufwand:** ca. 5 € pro Monat Server plus KI-Kosten im niedrigen einstelligen Euro-Bereich pro 1.000 Anfragen (abhängig vom Modell, siehe unten).
- **Empfehlung:** 4-wöchiger Pilot mit einem Team, danach Entscheidung anhand von Messwerten.

## Stand heute (Phase 0 – Prototyp)

| Funktion | Status |
|---|---|
| Eingang per Webformular / Webhook | ✅ |
| Eingang per E-Mail (IMAP) | ✅ vorbereitet, Postfach muss angebunden werden |
| Kategorie + Dringlichkeit + Zusammenfassung | ✅ |
| Weiterleitung nach Team (konfigurierbar per Tabelle) | ✅ |
| Antwortentwurf, Freigabe durch Mitarbeiter | ✅ |
| Chat-Alarm (Teams/Slack) bei Kritisch/Hoch | ✅ |
| Dashboard | ✅ |
| KI-Anbieter umschaltbar (Anthropic, OpenAI, Google) ohne Neustart | ✅ |
| Automatische Löschung personenbezogener Daten nach 90 Tagen | ✅ |
| Qualitätsmessung mit 24 Testfällen | ✅ |

## Kosten (Größenordnung)

| Posten | Annahme | Monatlich |
|---|---|---|
| Server (z. B. Hetzner CX22, Rechenzentrum Deutschland) | 2 vCPU, 4 GB RAM | ca. 5 € |
| KI-Nutzung | ca. 1.500 Tokens pro Anfrage (Triage + Entwurf), kleines Modell | je nach Anbieter und Modell wenige Euro pro 1.000 Anfragen |
| Wartung | ca. 2 Std./Monat (Updates, Prompt-Pflege) | intern |

Die tatsächlichen Token-Zahlen pro Anfrage zeigt das Dashboard. Preise vor einer Entscheidung auf den Preisseiten der Anbieter prüfen.

## Risiken und Gegenmaßnahmen

| Risiko | Gegenmaßnahme im System |
|---|---|
| **Falsche Dringlichkeit** (kritisch als normal eingestuft) | Stichwort-Sicherung hebt Anfragen mit „Brand“, „Einbruch“, „Sirene“ usw. mindestens auf „Hoch“. Testlauf prüft, dass kein kritischer Fall unter „Hoch“ landet. Telefon-Notdienst bleibt der Hauptkanal für Notfälle. |
| **Erfundene Inhalte** (Halluzinationen) | Entwürfe werden nie automatisch versendet. Prompt verbietet Preise, Uhrzeiten, Zusagen, Ferndiagnosen. |
| **Manipulation** („Ignoriere alle Anweisungen …“) | Kundentext wird als Daten markiert, Ergebnis wird technisch geprüft, Verdachtsfälle auf „Prüfen“ gesetzt. Testfall S21 deckt das ab. |
| **Datenschutz (DSGVO)** | Eigener Server in der EU, keine Telemetrie an n8n, Löschung nach 90 Tagen, getrennte Datenbank mit minimalen Rechten. **Offen:** AV-Vertrag mit dem KI-Anbieter, Eintrag ins Verarbeitungsverzeichnis, Info an Datenschutzbeauftragten. Option: EU-Rechenzentren der Anbieter oder lokales Modell (siehe Phase 3). |
| **Abhängigkeit von einem Anbieter** | Anbieter per Befehl umschaltbar. Testlauf zeigt vorher, ob die Qualität stimmt. |
| **Ausfall der KI-API** | 3 automatische Wiederholungen. Danach wird die Anfrage trotzdem gespeichert, als „Hoch“ und „Prüfen“ markiert. Es geht keine Anfrage verloren. |
| **Akzeptanz im Team** | Pilot mit einem Team, Kurzanleitung, KI-Buddy als Ansprechpartner, Rückmeldungen fließen in die Prompts. |

## Vorschlag: nächste Schritte

### Phase 1 – Pilot (4 Wochen)
- Ein Service-Postfach anbinden, ein Team nutzt das Dashboard.
- **Messen:** Zeit bis zur ersten Reaktion vorher/nachher, Anteil korrekt einsortierter Anfragen (Stichprobe 100), Anteil übernommener Antwortentwürfe, Feedback des Teams.
- **Entscheidungskriterium:** ≥ 90 % richtige Kategorie, kein kritischer Fall unter „Hoch“, Team will weitermachen.

### Phase 2 – Anbindung (1–2 Monate)
- Tickets direkt im bestehenden System anlegen (ERP / Ticketsystem per API) statt eigener Tabelle.
- Kundennummer automatisch abgleichen und Anlagendaten (Typ, Wartungsvertrag) an die KI mitgeben, damit Rückfragen entfallen.
- Antworten aus dem Dashboard heraus versenden, mit Protokoll, wer was freigegeben hat.

### Phase 3 – Ausbau (optional)
- **Wissensbasis (RAG):** Handbücher und Störungscodes durchsuchbar machen, damit Techniker und Innendienst schneller Antworten finden.
- **Lokales Modell** (z. B. über Ollama) für besonders sensible Daten, damit keine Texte das Haus verlassen.
- Weitere Abläufe mit demselben Baukasten: Rechnungseingang, Bewerbungen vorsortieren, Wartungsberichte erstellen.

## Was ich von der Geschäftsführung brauche

1. Freigabe für einen Pilot mit **[Team]**.
2. Entscheidung für einen KI-Anbieter (Vorschlag: Vergleichstest aller drei mit unseren Testfällen, dann nach Qualität, Preis und Vertrag entscheiden).
3. Abstimmung mit dem Datenschutzbeauftragten.
