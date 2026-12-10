# Skiprojekt – Thema 3 „Der/die ideale Skifahrer*in“

IMU-Auswertung (Movella DOT, 120 Hz) von 3 Proband*innen (Anfänger*in, gut, Profi) auf einem
gesteckten Kurs mit 6 Schwüngen (1. = Rechtsschwung) + Bremsschwung.
Sensoren: Sternum, rechter Oberschenkel (Mitte Femur), rechter Unterschenkel (Oberkante Skischuh).

```bash
pip install -r requirements.txt
python main.py                  # -> results/*.csv, results/figures/*.png
python poster/build_poster.py   # -> poster/Poster_Idealer_Skifahrer_STPAA.docx (FH-Vorlage, A3 -> Druck A1)
```

## Datenprüfung (vor der Auswertung)

| Befund | Behandlung |
|---|---|
| 160644: keine Fahrt (Sensortest) | ausgeschlossen |
| Zeile 0 jeder Datei: Acc/Gyr = 0 | verworfen |
| Einzelne Bitfehler (1e28–1e35) in 160713, 164351, 164805 | entfernt + interpoliert |
| Profi 163746: Sternum-Sensor B3 Akku leer, endet 2,5 s früher | Fahrt inkl. Bremsschwung vollständig erfasst, Schwerkraft-Check & Rauschen unauffällig → verwendet |
| Profi 164351/164805: Ersatzsensor B2 am Sternum | Rumpf-Kennwerte konsistent mit B3-Läufen → verwendet |
| Keine Hardware-Synchronisation | gemeinsamer Aufnahmestart; Oberschenkel–Schuh über Schnee-Vibrationen (5–20 Hz) geprüft: ±1 Sample, 163425 +6 Samples korrigiert |

## Methodik

1. **Orientierung**: Euler-Winkel der DOT-Sensorfusion → Quaternion/Rotationsmatrix (`xyz` extrinsisch).
   Verifiziert am Schwerkraftvektor: im Stillstand R·acc ≈ (0, 0, 9,81), Median-Abweichung 0,5–2,5°.
2. **Segmentwinkel** direkt aus der schwerkraftreferenzierten Sensorfusion (Sensor-X = Segmentlängsachse) –
   unabhängig von der Haltung im Stand (Anfänger*in stützt sich am Start auf die Stöcke, Rumpf ~40° geneigt).
   Der Stillstand vor Schwung 1 liefert nur die Skirichtung (Vorneigung des Unterschenkels). Kniewinkel =
   absoluter Winkel zwischen Ober- und Unterschenkelachse.
3. **Schwünge**: Nulldurchgänge der Gierrate des Skischuhs um die Lotrechte (1 Hz Tiefpass).
   Schwung 6 geht meist ohne Kantenwechsel in den Bremsschwung über → Trennung an der Gierraten-Senke.
4. **Kennwerte** (pro Schwung, pro Lauf, pro Stufe) – siehe `results/`. Zusätzlich:
   - Geschwindigkeit v = a_q/ω (Sternum-Horizontalbeschleunigung / Gierrate Ski, wo |ω| > 40 °/s)
   - Gleichgewichtsneigung arctan(a_q/g) und Kantwinkel / Gleichgewichtsneigung (geschwindigkeitsbereinigt)
   - Rhythmus als CV der Dauer von Schwungpaaren (1R+2L, 3R+4L, 5R+6L)
5. **Statistik**: deskriptiv, MW ± SD über Schwünge bzw. Läufe; keine Signifikanztests (n = 1 Person/Stufe).
   Schwelle für ein Defizit: S = (x̄_Profi + x̄_A,G)/2 mit x̄_A,G = Mittel aus Anfänger*in und Gut.

## Robustheit der Kennwerte

- **robust** (montage-unabhängig): Laufzeit, Schwungdauer, Rhythmus, Richtungsänderung,
  Rotation Rumpf/Ski, Phase Rumpf vs. Ski, Rumpf-Seitneigung, horizontale Rumpfbeschleunigung, Knie-Bewegungsumfang
- **modellabhängig** (Ski-Koordinatensystem aus Stand-Kalibrierung): Kantwinkel Unter-/Oberschenkel, Angulation
- Vor-/Rücklage wird nicht ausgewertet.
- Der Kurs war symmetrisch gesteckt, trotzdem ist die **L/R-Asymmetrie nicht belastbar**: Sie hängt davon ab,
  welcher Sensor die Schwunggrenzen definiert (nur das rechte Bein ist instrumentiert; das Außenbein dreht zuerst).
  Deshalb wird der Rhythmus über L+R-Paare berechnet und keine Seitenschwäche abgeleitet.
- Die Geschwindigkeit war nicht vorgegeben (Start aus dem Stand) → der Kantwinkel steigt mit v; die
  geschwindigkeitsbereinigte Kennzahl Kantwinkel/Gleichgewichtsneigung ist aussagekräftiger.

n = 1 Person pro Stufe → Fallbeschreibungen, keine verallgemeinerbaren Gruppenunterschiede.
