# Urlaubseinstellungen (Vacation settings)

[Deutsch](#deutsch) | [English](#english)

---

## Deutsch

Eine Home-Assistant-Integration, die für einen Urlaub mehrere Dinge gleichzeitig regelt:

- **Heizkörper** werden auf eine feste Temperatur gestellt (pro Gerät einstellbar). Wird die Temperatur von jemand anderem geändert, setzt die Integration sie sofort zurück (mit Schleifenschutz).
- **Steckdosen** werden in einem festen Zustand (ein oder aus) gehalten.
- **Automationen** werden deaktiviert. Am Ende werden nur die wieder aktiviert, die vorher aktiv waren.

Am Ende jeder Gruppe wird der **ursprüngliche Zustand wiederhergestellt**.

### Installation über HACS

1. HACS → drei Punkte oben rechts → **Benutzerdefinierte Repositories**.
2. Repository-URL einfügen, Typ **Integration** wählen, hinzufügen.
3. „Urlaubseinstellungen“ in HACS installieren und Home Assistant neu starten.
4. Einstellungen → Geräte & Dienste → **Integration hinzufügen** → „Urlaubseinstellungen“.
5. Beim Eintrag auf **Konfigurieren** klicken und Heizkörper, Steckdosen und Automationen auswählen.

### Bedienung

| Entität | Funktion |
|---|---|
| Schalter **Urlaubsmodus** | Ein = Urlaub gilt. Aus = **Abbruch**, alles wird wie nach einem regulären Ende wiederhergestellt. |
| **Start** | Gemeinsamer Beginn (Datum + Uhrzeit). Leer = sofort beim Einschalten. |
| **Ende Heizkörper / Steckdosen / Automationen** | Jeweils eigenes Ende. Leer = gilt, bis du den Schalter ausschaltest. |
| Buttons **Ende … löschen** | Leeren das jeweilige Ende (ein Datumsfeld lässt sich in der Oberfläche nicht leeren). |
| Sensor **Status** | `inactive`, `scheduled`, `active`, `paused`, `finished` plus Attribute je Gruppe und `next_change`. |
| Regler **Dauer der Unterbrechung** | 0,5 bis 20 Stunden (in 0,5-Schritten). |
| Schalter **Urlaub unterbrechen** | Ein = Unterbrechung für die eingestellte Dauer. Aus = sofort zurück in den Urlaub. |
| Sensor **Unterbrechung bis** | Ende der laufenden Unterbrechung (sonst leer). |
| Sensor **Unterbrechung endet in** | Restzeit der laufenden Unterbrechung, in denselben Einheiten wie die Countdowns (sonst leer). |
| Sensor **Urlaub beginnt in** | Restzeit bis zum Start (leer, wenn nichts geplant ist). |
| Sensor **Urlaub endet in** | Restzeit bis zum letzten Ende, ohne Ende "bis auf Widerruf". Einheiten unter **Konfigurieren** → **Countdown-Anzeige** (Tage, Stunden, Minuten, Sekunden). |

#### Urlaub unterbrechen

Willst du kurz Strom, Heizung oder Automationen nutzen: Dauer am Regler wählen und **Urlaub unterbrechen** einschalten. Dann gilt für die Dauer:

- **Heizkörper** haben wieder ihre ursprüngliche Temperatur und werden nicht zurückgesetzt.
- **Steckdosen** sind eingeschaltet.
- **Automationen**, die vorher aktiv waren, sind wieder aktiviert. Sie werden nicht nachträglich ausgeführt, nur beim nächsten echten Auslöser (auch einer, der gerade fällig ist).

Nach Ablauf oder beim Ausschalten des Schalters gilt wieder der Urlaub. Die Originalwerte von vor dem Urlaub bleiben dabei erhalten. Die Unterbrechung überlebt einen Neustart. Wird der Urlaubsmodus ausgeschaltet oder endet ein Bereich, endet die Unterbrechung dafür. Sie lässt sich nur starten, solange der Urlaub aktiv ist. Ändert man den Regler während einer Unterbrechung, läuft die Dauer ab diesem Moment neu.

Ein Ende sollte nach dem Start liegen. Die Eingabe wird immer gespeichert (die Datumsauswahl von Home Assistant setzt zuerst 00:00 Uhr, erst danach die Uhrzeit). Liegt ein Ende nicht nach dem Start, ist dieser Bereich nicht aktiv, und der Status-Sensor zeigt das im Attribut `invalid_end` an.

### Verhalten im Detail

- Die Originalwerte (Temperatur, Steckdosenzustand, Automation an/aus) werden gespeichert und überstehen Neustarts.
- Ist ein Gerät beim Start nicht erreichbar, wird die Regel angewendet, sobald es wieder verfügbar ist.
- Ist ein Gerät am Ende nicht erreichbar, versucht die Integration die Wiederherstellung später erneut.
- Schleifenschutz: Muss ein Gerät mehr als 5-mal in 5 Minuten korrigiert werden, pausiert die Integration 2 Minuten und schreibt eine Warnung ins Log.
- Heizkörper-Temperaturen werden auf den erlaubten Bereich des Geräts begrenzt (z. B. 16–23 °C bei Better Thermostat).
- Entfernst du die Integration, wird alles wiederhergestellt.

### Hinweis

Zuerst mit Testgeräten ausprobieren (eine Steckdose, ein Heizkörper, eine harmlose Automation).

---

## English

A Home Assistant integration that handles several things for a vacation:

- **Heaters** are set to a fixed temperature (per device). If someone changes it, it is reset immediately (with loop protection).
- **Sockets** are kept in a fixed state (on or off).
- **Automations** are disabled. At the end only those that were enabled before are enabled again.

At the end of each group the **original state is restored**.

### Installation via HACS

1. HACS → three dots top right → **Custom repositories**.
2. Paste the repository URL, choose type **Integration**, add.
3. Install "Urlaubseinstellungen" in HACS and restart Home Assistant.
4. Settings → Devices & services → **Add integration** → "Urlaubseinstellungen".
5. Click **Configure** on the entry and choose heaters, sockets and automations.

### Usage

| Entity | Purpose |
|---|---|
| Switch **Vacation mode** | On = vacation applies. Off = **cancel**, everything is restored as after a regular end. |
| **Start** | Shared start (date + time). Empty = immediately when switched on. |
| **End heaters / sockets / automations** | Separate ends. Empty = applies until you switch the mode off. |
| **Clear end …** buttons | Empty the respective end. |
| **Status** sensor | `inactive`, `scheduled`, `active`, `paused`, `finished` plus attributes per group and `next_change`. |
| **Interruption duration** slider | 0.5 to 20 hours (0.5 steps). |
| Switch **Interrupt vacation** | On = interruption for the chosen duration. Off = back to vacation right away. |
| **Interruption until** sensor | End of the running interruption (empty otherwise). |
| **Interruption ends in** sensor | Time left of the running interruption, in the same units as the countdowns (empty otherwise). |
| **Vacation starts in** sensor | Time left until the start (empty if nothing is scheduled). |
| **Vacation ends in** sensor | Time left until the last end, "until cancelled" without one. Units under **Configure** → **Countdown display** (days, hours, minutes, seconds). |

#### Interrupting the vacation

To use power, heating or automations for a while: choose the duration with the slider and switch on **Interrupt vacation**. For that time:

- **Heaters** have their original temperature again and are not reset.
- **Sockets** are switched on.
- **Automations** that were enabled before are enabled again. They are not run retroactively, only at their next real trigger (also one that is due right now).

When the time is over, or when you switch the switch off, the vacation applies again. The original values from before the vacation are kept. The interruption survives a restart. Switching the vacation mode off, or the end of a category, ends the interruption for it. It can only be started while the vacation is active. Changing the slider during an interruption restarts the duration from that moment.

An end should be after the start. Input is always saved (the Home Assistant date picker sets 00:00 first, the time afterwards). If an end is not after the start, that category is not active and the status sensor shows it in the `invalid_end` attribute.

### License

MIT
