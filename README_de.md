# TWAI

English: [README.md](README.md)

TWAI ist ein inoffizieller Mod für Total War: Attila. Läuft mit Vanilla-Attila und mit Overhaul- und Einheiten-Mods: TWAI liest bei jedem Start die Einheitenwerte aus deinen aktiven Mods. Funktioniert mit laufenden Spielständen (keine neue Kampagne nötig). Portiert von der Rome-II-Version. Getestet mit dem Mod Medieval Kingdoms 1212 AD (MK1212). Eine Python-KI führt das KI-Heer in deinen Schlachten. Sie liest einmal pro Sekunde den Stand der Schlacht und gibt jeder Einheit Befehle. Optional macht Claude (über die Claude-Code-CLI) am Anfang den Schlachtplan und prüft ihn während der Schlacht.

> Inoffizielle Fan-Mod. Nicht verbunden mit Creative Assembly, SEGA oder dem Team eines Spiel-Mods. TWAI enthält keine Spieldateien und keine Mod-Dateien. Siehe [NOTICE.md](NOTICE.md).

## Voraussetzungen

- Windows
- Total War: Attila auf Steam (mit oder ohne Mods; getestet mit Medieval Kingdoms 1212 AD (MK1212))
- Python 3.10 oder neuer (der Installer installiert es, wenn es fehlt, und fragt vorher)
- Optional, nur für Stufe 2 und 3: ein Claude-Abo und die Claude-Code-CLI

## Schnellstart

1. Lade die Release-ZIP herunter und entpacke sie. Rechtsklick auf die ZIP, "Eigenschaften", "Zulassen" anhaken, sonst warnt Windows bei jedem Knopf.
2. Doppelklick auf `1 Install TWAI.bat`. Es prüft Python (und bietet die Installation an, wenn es fehlt), sucht den Spielordner, kopiert das TWAI-Pack ins Spiel, baut einmal die Einheitendaten aus deinem installierten Spiel und deinen Mods (etwa 1 Minute) und bietet an, Claude Code zu installieren (antworte `n`, um ohne Claude zu spielen).
3. Doppelklick auf `2 Start TWAI.bat`. Attila startet über Steam. Lass das CMD-Fenster mit TWAI offen.
4. Der Attila-Launcher öffnet automatisch (nicht selbst öffnen) und öffne den Mod-Manager. Hake `TWAI_Claude_Attila` an (und deine anderen Mods, zum Beispiel MK1212).
5. Lade deine Kampagne und kämpfe. Viel Spaß!

Zum Entfernen schließe Attila und doppelklicke `3 Uninstall TWAI.bat`. Es zeigt, was TWAI auf deinen PC gebracht hat, und verschiebt es in den Papierkorb, wenn du mit `y` antwortest (Details: [GUIDE.md](GUIDE.md), Part 5).

## Zwei Wege zu spielen

**Ohne Claude (Stufe 1).** Die Python-Engine führt das Heer allein. Das ist gratis und braucht kein Login. Fehlt Claude Code oder bist du nicht angemeldet, startet TWAI von selbst auf Stufe 1. Mehr: [docs/public/ohne_claude.md](docs/public/ohne_claude.md) (Englisch: [without_claude.md](docs/public/without_claude.md)).

**Mit Claude (Stufe 2 und 3).** Claude macht am Anfang einen Plan und wird in der Schlacht wieder gefragt. Die Engine gibt trotzdem jeden Befehl. Fällt Claude aus, spielt die Engine allein weiter. Mehr: [docs/public/mit_claude.md](docs/public/mit_claude.md) (Englisch: [with_claude.md](docs/public/with_claude.md)).

## So funktioniert es

```mermaid
flowchart LR
    G["Attila Spiel"] --> L["Lua-Brücke im TWAI-Pack"]
    L -->|"jede Sekunde"| S["twai_state.txt"]
    S --> T["Python-Taktiker"]
    T --> O["twai_orders.txt"]
    O --> L
    L --> U["Einheiten"]
    C["Claude, Stufe 2 und 3"] -->|"Plan"| T
```

Die Lua-Brücke im Spiel schreibt einmal pro Sekunde den Stand der Schlacht in eine Datei und liest Befehle aus einer anderen. Der Python-Taktiker entscheidet jede Sekunde. Claude ist ein Seitenast: Er gibt Pläne, die Engine führt sie aus. Wie die Entscheidungen vom Feldherrn bis zur einzelnen Einheit laufen: [docs/public/entscheidungen.md](docs/public/entscheidungen.md).

## Schlachtarten

Feldschlachten, Belagerungen (Angriff und Verteidigung, Straßenkampf), Dorfschlachten, Fort-Schlachten, Fluss- und Brückenschlachten, Hinterhalte und Seeschlachten. Manches davon ist neu und wartet auf weitere Spieltests.

## Stand und Grenzen

- TWAI ist ein Hobbyprojekt in Entwicklung. Vieles ist neu und noch in Spieltests.
- Es führt das KI-Heer einer Kampagnenschlacht. Die Kampagnenkarte spielt es nicht.
- Die Attila-Version ist neu: getestet in Feld- und Dorfschlachten, andere Schlachtarten warten noch auf mehr Spieltests. Getesteter Mod: MK1212. Die Einheitendaten baut TWAI auf deinem PC aus den installierten Packs. Die Speicher-Leser (Müdigkeit, Moral) sind aus. 64 bit friendly: TWAI findet die Spielversion im Ordner `attila64` und fragt einmal, welche gestartet werden soll. Stadt- und Lagerkarten baut TWAI bei der Installation aus deinem Spiel und deinen Mods.
- Stufe 2 und 3 verbrauchen dein Claude-Nutzungslimit.

## Ganze Anleitung

Einrichten, Spielen und Hilfe bei Problemen: [GUIDE.md](GUIDE.md) (Englisch).
