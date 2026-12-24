# Vorarbeit: Bankversuch (F0, 23.12.2026)

**Ruht seit dem 24.12.2026.** Buchungen kommen bis auf Weiteres nur aus Dateien (CAMT, CSV). Das Skript und diese Notizen bleiben für später.

Notizen und Entscheidungen von vor der App, auf Deutsch.

## Die Frage

Kann leistma die Buchungen von DKB und N26 selbst holen, und taugen sie für den Abgleich? Davon hängt F2 ab. Fällt der Versuch schlecht aus, bleibt der Datei-Import (CAMT, CSV) aus F1; er ist ohnehin ein vollwertiger Weg.

Der Weg ist [Enable Banking](https://enablebanking.com), ein Kontoinformationsdienst, der Privatleuten den Zugriff auf eigene, vorher verknüpfte Konten erlaubt („restricted mode“). **Die Kontodaten laufen dabei über diesen Anbieter.** Wer das nicht will, bleibt beim Datei-Import.

## Zugang anlegen (macht jede Person selbst)

1. Auf <https://enablebanking.com/sign-in/> mit der E-Mail-Adresse anmelden; der Link kommt per Mail. Das Konto entsteht beim ersten Mal.
2. *API applications* → *Add a new application*:
   - Umgebung **Production**
   - den privaten Schlüssel **im Browser erzeugen lassen**
   - ein Name und eine Beschreibung
   - Rücksprungadresse (*redirect URL*): eine https-Adresse unter einer **eigenen** Domain, am besten gleich die spätere der App mit `/bank` am Ende. Dort muss noch nichts laufen.
   - E-Mail für den Datenschutz, Adresse der Datenschutzerklärung und der Nutzungsbedingungen. Von Hand geprüft werden sie laut Doku für die unbeschränkte Freischaltung, die hier niemand braucht.
3. *Register*. Der Browser speichert `<Kennung>.pem` bei den Downloads. **Den Namen nicht ändern**, er ist die Kennung der Anwendung.
4. *Activate by linking accounts* und die eigenen Konten verknüpfen, je Bank einmal. Danach ist die Anwendung aktiv und liest nur diese Konten.
5. Den Schlüssel ablegen:

   ```sh
   mkdir -p -m 700 ~/.config/leistma
   mv ~/Downloads/*-*-*-*-*.pem ~/.config/leistma/
   chmod 600 ~/.config/leistma/*.pem
   ```

Nicht gelesen, weil die Seite nur mit JavaScript erscheint: die Nutzungsbedingungen des Anbieters mit dem Abschnitt „Restriction of Use“. Bitte beim Anmelden ansehen.

## Der Versuch

`spike/bank_probe.py` schreibt auf, wie die Antworten aufgebaut sind: Feldnamen, Typen, Anzahlen. Keine Namen, Kontonummern, Beträge oder Verwendungszwecke.

```sh
python3 spike/bank_probe.py --selftest   # ohne Netz
python3 spike/bank_probe.py banks        # Sind N26, DKB und Trade Republic dabei? Ohne Zustimmung
python3 spike/bank_probe.py link DKB     # Zustimmung bei der Bank, danach wird sofort gelesen
python3 spike/bank_probe.py link N26
python3 spike/bank_probe.py ask DKB      # am nächsten Tag: Bleiben die Kennungen gleich?
python3 spike/bank_probe.py ask N26
python3 spike/bank_probe.py forget       # Zustimmungen zurückziehen, Antworten löschen
```

- Die Zustimmung gilt zehn Tage und nur für Salden und Buchungen. Überweisen kann das Skript nicht.
- Berichte: `~/.cache/leistma/probe/report-*.md`. Die echten Antworten liegen daneben in `raw/`, nur für den eigenen Benutzer lesbar, außerhalb der Nextcloud; `forget` löscht sie.
- `link` liest sofort, weil viele Banken die ganze Historie nur in der ersten Stunde nach der Zustimmung hergeben, danach oft nur 90 Tage.

## Woran das Ergebnis gemessen wird

| Frage | Gut genug für F2 | Sonst |
|---|---|---|
| Ist die Bank dabei? | gelistet und verknüpfbar | Datei-Import |
| Bleibt `entry_reference` am nächsten Tag gleich? | bei allen gebuchten Umsätzen, ohne Doppelte | Abgleich über Tag, Betrag, Gegenseite, Text und Kontostand; Zweifel in die Prüfliste |
| Gegenseite und Verwendungszweck | bei fast allen gefüllt | Zuordnen wird Handarbeit: Datei-Import vorziehen |
| Wie weit zurück? | ein Jahr oder mehr | Vorgeschichte einmal aus der Datei |
| Vorgemerkte Umsätze | als `PDNG` erkennbar | nicht einlesen, bis sie gebucht sind |

## Was vorher feststeht (Stand 23.12.2026)

- **DKB** steht auf der Länderseite des Anbieters. **N26** steht dort auf keiner der geprüften Seiten (DE, AT, ES, FR, IT, NL); es gibt nur Berichte von Nutzern. `banks` klärt es.
- **Trade Republic** ist gelistet, liefert laut Anbieter aber nur Betrag, Währung und Buchungstag. Deshalb der CSV-Export aus der App.
- Depots sind von der Schnittstelle nicht erfasst (PSD2 gilt für Zahlungskonten).
- Zustimmungen gelten bei den meisten Banken höchstens 180 Tage; im Hintergrund sind oft vier Abrufe am Tag erlaubt.
- `transaction_id` ist laut Doku nicht dauerhaft und taugt nicht zum Abgleich; `entry_reference` fehlt bei manchen Banken oder kommt doppelt vor. Konten erkennt man über Zustimmungen hinweg an `identification_hash`.
- GoCardless (früher Nordigen) nimmt niemanden mehr auf. Das kann hier auch passieren, deshalb bleibt die Bank ein austauschbarer Zusatz.

Quellen: <https://enablebanking.com/docs/api/reference/>, <https://enablebanking.com/docs/api/quick-start/>, <https://enablebanking.com/docs/api/linked-accounts/>

## Ergebnis des Versuchs

Nicht gelaufen, zurückgestellt.
