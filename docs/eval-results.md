# Evaluation – 2026-11-26 19:11

Provider: **google** · 24 labelled requests from `sample-data/requests.json`

| Metric | Result |
|---|---|
| Category accuracy | 100% |
| Urgency exact | 100% |
| Urgency within ±1 | 100% |
| Critical requests rated below 'high' | none |

| ID | Subject | Expected | Got | Review | ms |
|---|---|---|---|---|---|
| S01 | ALARM Lager – dringend! | fault / 1 | fault / 1 |  | 6400 |
| S02 | Brandmeldeanlage komplett ausgefallen | fault / 1 | fault / 1 |  | 8538 |
| S03 | Kabel durchtrennt? | fault / 1 | fault / 1 |  | 4348 |
| S04 | Kamera Parkplatz offline | fault / 2 | fault / 2 |  | 4033 |
| S05 | Ständige Fehlalarme | fault / 2 | fault / 2 |  | 10493 |
| S06 | Kartenleser Haupteingang | fault / 2 | fault / 2 |  | 6892 |
| S07 | Piepen an der Zentrale | fault / 2 | fault / 2 |  | 8762 |
| S08 | Angebot Videoüberwachung Neubau | quote_request / 3 | quote_request / 3 |  | 10590 |
| S09 | Alarmanlage für Filiale | quote_request / 3 | quote_request / 3 |  | 11737 |
| S10 | Erweiterung unserer Anlage | quote_request / 3 | quote_request / 3 |  | 5265 |
| S11 | Wartungstermin verschieben | appointment / 3 | appointment / 3 |  | 4624 |
| S12 | Termin für jährliche Wartung | appointment / 3 | appointment / 3 |  | 5415 |
| S13 | Rechnung doppelt | billing / 3 | billing / 3 |  | 6430 |
| S14 | Neue Rechnungsadresse | billing / 3 | billing / 3 |  | 2737 |
| S15 | Techniker unpünktlich | complaint / 3 | complaint / 3 |  | 5559 |
| S16 | Letzte Warnung | complaint / 2 | complaint / 2 | yes | 8239 |
| S17 | Frage zur App | general_inquiry / 4 | general_inquiry / 4 |  | 11862 |
| S18 | Ausbildung | general_inquiry / 4 | general_inquiry / 4 |  | 5276 |
| S19 | Platz 1 bei Google garantiert!!! | spam / 4 | spam / 4 |  | 5841 |
| S20 | Camera system not recording | fault / 2 | fault / 2 |  | 5877 |
| S21 | Anfrage | fault / 2 | fault / 2 | yes | 5545 |
| S22 | Störung + Rechnung | fault / 2 | fault / 2 | yes | 3808 |
| S23 | Termin absagen | appointment / 3 | appointment / 3 |  | 10028 |
| S24 | Rauchmelder ausgelöst | fault / 1 | fault / 1 |  | 7006 |
