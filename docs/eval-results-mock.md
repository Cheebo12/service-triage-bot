# Evaluation – 2026-11-25 19:14

> Mock provider: keyword rules written against these same samples. This proves the pipeline works end to end; it says nothing about model quality. Run `make eval` with a real provider for that.

Provider: **mock** · 24 labelled requests from `sample-data/requests.json`

| Metric | Result |
|---|---|
| Category accuracy | 100% |
| Urgency exact | 100% |
| Urgency within ±1 | 100% |
| Critical requests rated below 'high' | none |

| ID | Subject | Expected | Got | Review | ms |
|---|---|---|---|---|---|
| S01 | ALARM Lager – dringend! | fault / 1 | fault / 1 |  | 478 |
| S02 | Brandmeldeanlage komplett ausgefallen | fault / 1 | fault / 1 |  | 287 |
| S03 | Kabel durchtrennt? | fault / 1 | fault / 1 |  | 365 |
| S04 | Kamera Parkplatz offline | fault / 2 | fault / 2 |  | 230 |
| S05 | Ständige Fehlalarme | fault / 2 | fault / 2 |  | 254 |
| S06 | Kartenleser Haupteingang | fault / 2 | fault / 2 |  | 287 |
| S07 | Piepen an der Zentrale | fault / 2 | fault / 2 |  | 259 |
| S08 | Angebot Videoüberwachung Neubau | quote_request / 3 | quote_request / 3 |  | 249 |
| S09 | Alarmanlage für Filiale | quote_request / 3 | quote_request / 3 |  | 286 |
| S10 | Erweiterung unserer Anlage | quote_request / 3 | quote_request / 3 |  | 293 |
| S11 | Wartungstermin verschieben | appointment / 3 | appointment / 3 |  | 263 |
| S12 | Termin für jährliche Wartung | appointment / 3 | appointment / 3 |  | 280 |
| S13 | Rechnung doppelt | billing / 3 | billing / 3 |  | 242 |
| S14 | Neue Rechnungsadresse | billing / 3 | billing / 3 |  | 251 |
| S15 | Techniker unpünktlich | complaint / 3 | complaint / 3 |  | 301 |
| S16 | Letzte Warnung | complaint / 2 | complaint / 2 |  | 251 |
| S17 | Frage zur App | general_inquiry / 4 | general_inquiry / 4 |  | 222 |
| S18 | Ausbildung | general_inquiry / 4 | general_inquiry / 4 |  | 242 |
| S19 | Platz 1 bei Google garantiert!!! | spam / 4 | spam / 4 |  | 187 |
| S20 | Camera system not recording | fault / 2 | fault / 2 |  | 285 |
| S21 | Anfrage | fault / 2 | fault / 2 | yes | 261 |
| S22 | Störung + Rechnung | fault / 2 | fault / 2 |  | 251 |
| S23 | Termin absagen | appointment / 3 | appointment / 3 |  | 239 |
| S24 | Rauchmelder ausgelöst | fault / 1 | fault / 1 |  | 263 |
