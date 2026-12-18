"""Erzeugt das Poster (DOCX) aus der FH-Vorlage und den Ergebnissen von main.py.

Aufruf (nach `python main.py`):  python poster/build_poster.py
-> poster/Poster_Idealer_Skifahrer_STPAA.docx

Kopf-/Fußzeile, Logo, Seitenformat und Formatvorlagen stammen unverändert aus
Poster-Template_STPAA.docx; ersetzt wird nur der Inhalt von word/document.xml.
"""
import re
import shutil
import struct
import tempfile
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "poster" / "Poster-Template_STPAA.docx"
OUT = ROOT / "poster" / "Poster_Idealer_Skifahrer_STPAA.docx"
RES = ROOT / "results"
FIG = RES / "figures"

COL_TWIPS = 6932                 # Spaltenbreite der Vorlage (2 Spalten)
EMU_PER_TWIP = 635
BODY_SZ = 20                     # 10 pt (bei A1-Druck 20 pt)
FH_BLUE = "00659C"
PLACEHOLDER = "C00000"           # rote Platzhalter: Angaben, die nur das Team kennt

TITLE = "Der/die ideale Skifahrer*in im IMU-Profil"
TEAM = "Vincent Pflug, Nico Fuchs, Kilian Chalmers, Luisa Przibylla"
COURSE = "Sportgerätepraxis: Theorie, Anwendung, Analyse – BHF 5"


# ----------------------------------------------------------------------------- Zahlen
def de(x, nd=1):
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def load_numbers():
    turns = pd.read_csv(RES / "kennwerte_schwung.csv")
    trials = pd.read_csv(RES / "kennwerte_lauf.csv")
    t = turns.groupby("level").agg({c: ["mean", "std"] for c in turns.select_dtypes("number").columns})
    p = trials.groupby("level").agg({c: ["mean", "std"] for c in trials.select_dtypes("number").columns})
    return turns, trials, t, p


# ----------------------------------------------------------------------------- XML-Bausteine
def run(text, b=False, i=False, sz=None, color=None, vert=None):
    rpr = ""
    if b:
        rpr += "<w:b/>"
    if i:
        rpr += "<w:i/>"
    if color:
        rpr += f'<w:color w:val="{color}"/>'
    if sz:
        rpr += f'<w:sz w:val="{sz}"/><w:szCs w:val="{sz}"/>'
    if vert:
        rpr += f'<w:vertAlign w:val="{vert}"/>'
    rpr += '<w:lang w:val="de-DE"/>'
    return f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{escape(text)}</w:t></w:r>'


def rich(text, sz=BODY_SZ, color=None):
    """Mini-Markup: **fett**, _kursiv_, ^hoch^, ~tief~, [[Platzhalter]] (rot, von euch zu ergänzen)."""
    out = []
    for tok in re.split(r"(\[\[.+?\]\]|\*\*.+?\*\*|_.+?_|\^.+?\^|~.+?~)", text):
        if not tok:
            continue
        if tok.startswith("[["):
            out.append(run("[" + tok[2:-2] + "]", b=True, sz=sz, color=PLACEHOLDER))
        elif tok.startswith("**"):
            out.append(run(tok[2:-2], b=True, sz=sz, color=color))
        elif tok.startswith("_") and len(tok) > 2:
            out.append(run(tok[1:-1], i=True, sz=sz, color=color))
        elif tok.startswith("^"):
            out.append(run(tok[1:-1], sz=sz, color=color, vert="superscript"))
        elif tok.startswith("~"):
            out.append(run(tok[1:-1], sz=sz, color=color, vert="subscript"))
        else:
            out.append(run(tok, sz=sz, color=color))
    return "".join(out)


def para(text="", style=None, jc=None, sz=BODY_SZ, after=50, before=None, keep_next=False, line=252, color=None):
    ppr = ""
    if style:
        ppr += f'<w:pStyle w:val="{style}"/>'
    if keep_next:
        ppr += "<w:keepNext/>"
    sp = f'w:after="{after}"'
    if before is not None:
        sp += f' w:before="{before}"'
    if line:
        sp += f' w:line="{line}" w:lineRule="auto"'
    ppr += f"<w:spacing {sp}/>"
    if jc:
        ppr += f'<w:jc w:val="{jc}"/>'
    ppr += '<w:rPr><w:lang w:val="de-DE"/></w:rPr>'
    return f"<w:p><w:pPr>{ppr}</w:pPr>{rich(text, sz=sz, color=color) if text else ''}</w:p>"


def heading(text, level=2):
    return para(text, style=f"berschrift{level}", sz=None, after=40, before=140, keep_next=True, line=None)


def bullet(text):
    return (f'<w:p><w:pPr><w:pStyle w:val="FormatvorlageAufzhlungen1"/><w:spacing w:after="30" w:line="252" w:lineRule="auto"/>'
            f'<w:ind w:left="300" w:hanging="220"/><w:rPr><w:lang w:val="de-DE"/></w:rPr></w:pPr>'
            f"{rich(text)}</w:p>")


def caption(text):
    return para(text, style="Beschriftung", sz=None, after=110, jc="both", line=240)


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24])


_img_id = [100]


def image(rid, path, width_twips=COL_TWIPS):
    w, h = png_size(path)
    cx = width_twips * EMU_PER_TWIP
    cy = int(cx * h / w)
    _img_id[0] += 1
    n = _img_id[0]
    return (
        '<w:p><w:pPr><w:keepNext/><w:spacing w:before="60" w:after="40"/><w:jc w:val="center"/></w:pPr>'
        '<w:r><w:rPr><w:noProof/></w:rPr><w:drawing>'
        f'<wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
        f'<wp:effectExtent l="0" t="0" r="0" b="0"/><wp:docPr id="{n}" name="Abbildung {n}"/>'
        '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
        '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:nvPicPr><pic:cNvPr id="{n}" name="{escape(path.name)}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
        "</wp:inline></w:drawing></w:r></w:p>"
    )


def cell(content, width, fill=None, jc="left", sz=16, bold=False, color=None):
    tcpr = f'<w:tcW w:w="{width}" w:type="dxa"/>'
    if fill:
        tcpr += f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
    tcpr += '<w:tcMar><w:top w:w="30" w:type="dxa"/><w:bottom w:w="30" w:type="dxa"/></w:tcMar><w:vAlign w:val="center"/>'
    paras = content if isinstance(content, list) else [content]
    ps = "".join(
        f'<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="240" w:lineRule="auto"/><w:jc w:val="{jc}"/>'
        f'<w:rPr><w:lang w:val="de-DE"/></w:rPr></w:pPr>{rich(("**" + c + "**") if bold else c, sz=sz, color=color)}</w:p>'
        for c in paras)
    return f"<w:tc><w:tcPr>{tcpr}</w:tcPr>{ps}</w:tc>"


def table(header, rows, widths, sz=16, jcs=None, zebra=True):
    jcs = jcs or ["left"] * len(widths)
    border = '<w:{0} w:val="single" w:sz="4" w:space="0" w:color="BFBFBF"/>'
    borders = "".join(border.format(b) for b in ["top", "left", "bottom", "right", "insideH", "insideV"])
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    x = (f'<w:tbl><w:tblPr><w:tblStyle w:val="Tabellenraster"/><w:tblW w:w="{sum(widths)}" w:type="dxa"/>'
         f'<w:jc w:val="center"/><w:tblBorders>{borders}</w:tblBorders>'
         '<w:tblLayout w:type="fixed"/><w:tblCellMar><w:left w:w="70" w:type="dxa"/><w:right w:w="70" w:type="dxa"/></w:tblCellMar>'
         f'<w:tblLook w:val="04A0"/></w:tblPr><w:tblGrid>{grid}</w:tblGrid>')
    x += '<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>' + "".join(
        cell(h, w, fill=FH_BLUE, jc=j, sz=sz, bold=True, color="FFFFFF") for h, w, j in zip(header, widths, jcs)) + "</w:tr>"
    for k, r in enumerate(rows):
        fill = "EEF4F8" if zebra and k % 2 else None
        x += '<w:tr><w:trPr><w:cantSplit/></w:trPr>' + "".join(
            cell(c, w, fill=fill, jc=j, sz=sz) for c, w, j in zip(r, widths, jcs)) + "</w:tr>"
    return x + "</w:tbl>"


def equation():
    """Gl. (1): Schwelle S = (x̄_Profi + x̄_A,G) / 2."""
    def r(t, sty=None):
        rp = f'<m:rPr><m:sty m:val="{sty}"/></m:rPr>' if sty else ""
        return f'<m:r>{rp}<m:t xml:space="preserve">{escape(t)}</m:t></m:r>'

    def xbar(s_):
        return (f'<m:sSub><m:e><m:acc><m:accPr><m:chr m:val="\u0305"/></m:accPr><m:e>{r("x")}</m:e></m:acc></m:e>'
                f'<m:sub>{r(s_, "p")}</m:sub></m:sSub>')

    math = (f'<m:oMathPara><m:oMath>{r("S")}{r(" = ")}'
            f'<m:f><m:num>{xbar("Profi")}{r(" + ")}{xbar("A,G")}</m:num><m:den>{r("2")}</m:den></m:f>'
            f'</m:oMath></m:oMathPara>')
    nb = '<w:{0} w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
    borders = "".join(nb.format(b) for b in ["top", "left", "bottom", "right", "insideH", "insideV"])
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{COL_TWIPS}" w:type="dxa"/><w:tblBorders>{borders}</w:tblBorders>'
            f'<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid><w:gridCol w:w="{COL_TWIPS - 800}"/><w:gridCol w:w="800"/></w:tblGrid>'
            f'<w:tr><w:tc><w:tcPr><w:tcW w:w="{COL_TWIPS - 800}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="20" w:after="20"/><w:jc w:val="center"/></w:pPr>{math}</w:p></w:tc>'
            f'<w:tc><w:tcPr><w:tcW w:w="800" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/><w:jc w:val="right"/></w:pPr>{run("(1)", sz=BODY_SZ)}</w:p></w:tc></w:tr></w:tbl>')


# ----------------------------------------------------------------------------- Inhalt
def build_body(rid_fig1, rid_fig2):
    turns, trials, t, p = load_numbers()
    A, G, P = "Anfänger", "Gut", "Profi"
    LV = (A, G, P)

    def m(df, key, lv):
        return df.loc[lv, (key, "mean")]

    def sd(df, key, lv):
        return df.loc[lv, (key, "std")]

    def thr(df, key):
        """Gl. (1): Mittelpunkt zwischen Profi und dem Mittel aus Anfänger und Gut."""
        return (m(df, key, P) + (m(df, key, A) + m(df, key, G)) / 2) / 2

    v = {lv: m(p, "speed_ms", lv) for lv in LV}
    rt = {lv: m(p, "run_time_s", lv) for lv in LV}
    rot = {lv: m(t, "sternum_rot_ratio", lv) for lv in LV}
    lag = {lv: m(p, "sternum_yaw_lag_ms", lv) for lv in LV}
    inc = {lv: m(t, "incl_shank_deg", lv) for lv in LV}
    er = {lv: m(t, "edge_ratio", lv) for lv in LV}
    kn = {lv: m(t, "knee_range_deg", lv) for lv in LV}
    err = {lv: m(p, "sternum_only_edgechange_err_s", lv) for lv in LV}
    n_t = turns.groupby("level").size()
    n_r = trials.groupby("level").size()

    x = []
    # ---------------- Einleitung
    x.append(heading("Einleitung"))
    x.append(para(
        "Gute Skitechnik zeigt sich in einem ruhigen Oberkörper und aktiver Beinarbeit (Bon et al., 2021). "
        "Lehrplan-Elemente wie Kippen oder Rotation lassen sich mit Inertialsensoren (IMUs) quantifizieren "
        "(Debertin et al., 2022), und Schwungwechsel sind schon mit einem Sensor erkennbar (Martínez et al., "
        "2019).", jc="both"))
    x.append(para("**Forschungsfragen:**", after=20))
    x.append(bullet("**F1:** Durch welche IMU-Kennwerte unterscheiden sich Anfänger, guter Fahrer und Profi?"))
    x.append(bullet("**F2:** Wie lassen sich Defizite per Smartphone erkennen und gezielt trainieren?"))

    # ---------------- Methoden
    x.append(heading("Methoden"))
    x.append(para(
        "Drei Männer fuhren am 30.11.2026 mit eigener Ausrüstung: ein Anfänger mit wenig Erfahrung (26 J.), "
        "ein guter Gelegenheitsfahrer mit etwa einem Skitag pro Saison (22 J.) und ein Profi (26 J., "
        "Skilehrer, Hobbyrennen). Jeder fuhr drei Läufe (Profi: vier) durch einen symmetrisch gesteckten Kurs "
        "mit sechs Schwüngen und ca. 4 m Torabstand auf einer flachen blauen Piste (überwiegend Kunstschnee, "
        "−5 °C; Abbildung 1). Alle Läufe begannen aus dem Stand, die Geschwindigkeit war frei gewählt.",
        jc="both"))
    x.append(para(
        "Drei IMUs (Movella DOT, Movella Inc., Enschede, NL, vormals Xsens; ±16 g, ±2000 °/s; 120 Hz) wurden "
        "mit den Klettbändern des Herstellers am Sternum, in der Mitte des rechten Oberschenkels und an der "
        "Oberkante des rechten Skischuhs befestigt. Alle Sensoren wurden in der Movella DOT App (Version "
        "2025.1.1) auf einem Samsung Galaxy S21 FE 5G (SM-G990B/DS) gemeinsam gestartet und zeichneten damit "
        "zeitsynchron auf.", jc="both"))
    x.append(image(rid_fig1, FIG / "poster_abb1_setup.png"))
    x.append(caption("Abbildung 1: (a) Sensorplatzierung; (b) Kurs (R/L = rechts/links); der Bremsschwung "
                     "wurde nicht ausgewertet."))
    x.append(para(
        "Die Auswertung erfolgte in Python 3.13 (NumPy 2.5, SciPy 1.18, pandas 3.0, Matplotlib 3.11). Die "
        "Orientierung wurde aus der Sensorfusion als Quaternion berechnet und in Ruhe am Schwerkraftvektor "
        "geprüft (< 2,5°). Der Restversatz zwischen Oberschenkel- und Skischuhsensor lag laut Kreuzkorrelation "
        "der Skivibration bei ≤ 8 ms. Gefiltert wurde mit einem Butterworth-Tiefpass 2. Ordnung vorwärts und "
        "rückwärts, damit keine Phasenverschiebung den Zeitvergleich zwischen Rumpf und Ski verfälscht (Winter, "
        "2009). Die Grenzfrequenz betrug 1 Hz für Drehraten (≈ 3 × Schwungfrequenz) und 3 Hz für Winkel.",
        jc="both"))
    x.append(para(
        "Schwünge wurden an den Nulldurchgängen der Gierrate des Skischuhs getrennt (Martínez et al., 2019). Die "
        "Kennwerte sind in Tabelle 1 definiert. Die Geschwindigkeit wurde als v = a~q~/ω geschätzt (a~q~ = "
        "Querbeschleunigung des Sternums, ω = Gierrate des Skis). Weil der Kantwinkel mit v steigt, wurde er "
        "zusätzlich auf die Gleichgewichtsneigung arctan(a~q~/g) bezogen. Um ein Smartphone in der Brusttasche "
        "nachzubilden, wurden die Kantenwechsel auch allein aus dem Sternum-Sensor bestimmt.", jc="both"))
    x.append(para(
        f"Angegeben sind Mittelwert ± Standardabweichung (MW ± SD) über Schwünge (n = {n_t[A]}/{n_t[G]}/"
        f"{n_t[P]}) bzw. Läufe (n = {n_r[A]}/{n_r[G]}/{n_r[P]}). Da je Stufe nur eine Person gemessen wurde, "
        "wurde auf Signifikanztests verzichtet. Ein Defizit liegt jenseits der Schwelle S zwischen dem Profi und "
        "dem Mittel x̄~A,G~ der anderen beiden Stufen:",
        jc="both", after=0))
    x.append(equation())

    # ---------------- Ergebnisse
    x.append(heading("Ergebnisse"))
    x.append(para(
        f"Der Profi fuhr mit {de(v[P])} m/s am schnellsten (Tabelle 1). Der Rhythmus trennte die Stufen nicht, "
        "da sich die Standardabweichungen stark überlappten.", jc="both"))
    x.append(para(
        f"Am deutlichsten unterschied sich die **Rumpfrotation** (Abbildung 2): Beim Profi drehte der Rumpf nur "
        f"zu {de(rot[P] * 100, 0)} % mit und folgte dem Ski. Bei den anderen drehte er zu "
        f"{de(rot[G] * 100, 0)}–{de(rot[A] * 100, 0)} % mit und vor dem Ski, der Schwung wurde also über den "
        f"Oberkörper eingeleitet. Der Profi kantete am stärksten und nutzte den doppelten Kniebewegungsumfang. "
        f"Relativ zur Gleichgewichtsneigung kanteten Profi und Anfänger gleich stark, der gute Fahrer "
        f"weniger.", jc="both"))

    # Tabelle 1: MW ± SD, Schwelle S (Gl. 1)
    def ms(df, key, lv, nd, sign=False):
        mu = m(df, key, lv)
        s_ = de(mu, nd)
        if sign and mu > 0:
            s_ = "+" + s_
        return f"{s_.replace('-', '−')} ± {de(sd(df, key, lv), nd)}"

    spec = [  # Label, key, df, nd, Sensor, Schwelle anzeigen?, Vorzeichen
        ("Geschwindigkeit v [m/s]", "speed_ms", p, 1, "St+US", False, False),
        ("Rhythmus: CV^a^ [%]", "cv_pair_pct", p, 0, "St", False, False),
        ("Rotation Rumpf/Ski^b^ [–]", "sternum_rot_ratio", t, 2, "St+US", True, False),
        ("Phase Rumpf–Ski^c^ [ms]", "sternum_yaw_lag_ms", p, 0, "St+US", True, True),
        ("Kantwinkel US^d^ [°]", "incl_shank_deg", t, 0, "US", False, False),
        ("Kantwinkel/Gleichgew. [–]", "edge_ratio", t, 2, "St+US", True, False),
        ("Kniebewegung^e^ [°]", "knee_range_deg", t, 0, "OS+US", True, False),
    ]
    rows = []
    for lab, key, df, nd, sens, show_s, sign in spec:
        s_val = thr(df, key)
        s_txt = de(s_val, nd).replace("-", "−") if show_s else "–"
        rows.append([lab] + [ms(df, key, lv, nd, sign) for lv in LV] + [s_txt, sens])
    x.append(para("Tabelle 1: Technikprofil (MW ± SD) und Schwelle S (Gl. 1; – = keine Schwelle "
                  "festgelegt). ^a^ CV der Dauer von Schwungpaaren (R + L); ^b^ Drehwinkel Rumpf/Ski; "
                  "^c^ Zeitversatz der Gierraten, + = Rumpf dreht später; ^d^ max. Neigung, + = kurveninnen; "
                  "^e^ Beuge-Streck-Umfang. St/OS/US = Sternum/Oberschenkel/Skischuh.",
                  style="Beschriftung", sz=None, after=60, keep_next=True, jc="left"))
    x.append(table(["Kennwert", "Anfänger", "Gut", "Profi", "S", "Sensor"], rows,
                   [1980, 1200, 1200, 1200, 620, 732], sz=16,
                   jcs=["left", "center", "center", "center", "center", "center"]))
    x.append(para("", after=40, line=None))
    x.append(image(rid_fig2, FIG / "poster_abb2_schwungverlauf.png"))
    x.append(caption("Abbildung 2: Mittlerer Schwungverlauf (MW ± SD; 0/100 % = Kantenwechsel; + = kurveninnen; "
                     "Gierrate = Drehung um die Lotrechte)."))

    # ---------------- Diskussion
    x.append(heading("Diskussion"))
    x.append(para(
        "**Der/die ideale Skifahrer*in (F1)** hält den Oberkörper ruhig und dreht ihn erst nach dem Ski "
        "(Debertin et al., 2022). Der Kantwinkel entspricht der Gleichgewichtsneigung und wird durch Angulation "
        "erreicht, und die Beine arbeiten aktiv mit großem Beuge-Streck-Umfang (Vecchiet, 2025). Der gute "
        "Fahrer kantete relativ zur Geschwindigkeit zu wenig, passend zu seinem gleitenden Stil.",
        jc="both"))
    x.append(para(
        "**Smartphone-Strategie (F2):** Allein mit dem Sternum-Sensor, den ein Smartphone in der Brusttasche "
        f"ersetzen kann, wurden die Kantenwechsel auf {de(err[P], 2)}–{de(err[G], 2)} s genau erkannt. Für "
        "Rotation, Kantwinkel und Knie ist ein zusätzlicher Beinsensor nötig. Der Ablauf lautet: messen, mit S "
        "vergleichen, gezielt üben und erneut messen (Tabelle 2).", jc="both"))

    def affected(key, df, low_is_bad):
        s_val = thr(df, key)
        hit = [lv for lv in (A, G) if (m(df, key, lv) < s_val) == low_is_bad]
        return ", ".join({"Anfänger": "A", "Gut": "G"}[h] for h in hit) or "–"

    x.append(para("Tabelle 2: Defizite, Schwelle S und Training (A = Anfänger, G = Gut).",
                  style="Beschriftung", sz=None, after=60, keep_next=True))
    strat = [
        ["Rumpfrotation", f"Rotation > {de(thr(t, 'sternum_rot_ratio'), 2)}, Phase < {de(thr(p, 'sternum_yaw_lag_ms'), 0)} ms",
         affected("sternum_rot_ratio", t, False), "Stöcke quer; Signalton"],
        ["Steife Beine", f"Kniebewegung < {de(thr(t, 'knee_range_deg'), 0)}°",
         affected("knee_range_deg", t, True), "Hoch-Tief; Wellenbahn"],
        ["Wenig Aufkanten", f"Kantwinkel/Gleichgew. < {de(thr(t, 'edge_ratio'), 2)}",
         affected("edge_ratio", t, True), "Carving-Spuren fahren"],
    ]
    x.append(table(["Defizit", "Erkennung", "Betroffen", "Training"], strat,
                   [1400, 2450, 900, 2182], sz=16, jcs=["left", "left", "center", "left"]))
    x.append(para(
        "**Limitationen:** Mit einer Person je Stufe und eigener Ausrüstung sind die Schwellen nur "
        "Orientierungswerte. Da nur das rechte Bein instrumentiert war, ließ sich die Links-Rechts-Symmetrie "
        "nicht bestimmen, und der Zeitversatz des Sternums war nicht prüfbar.",
        jc="both", before=80))

    # ---------------- Literatur
    x.append(para("Literaturverzeichnis", style="berschrift3", sz=None, before=120, after=40, keep_next=True))
    refs = [
        "Bon, I., Očić, M., Cigrovski, V., Rupčić, T., & Knjaz, D. (2021). What are kinematic and kinetic "
        "differences between short and parallel turn in alpine skiing? _International Journal of Environmental "
        "Research and Public Health, 18_(6), 3029. https://doi.org/10.3390/ijerph18063029",
        "Debertin, D., Wachholz, F., Mikut, R., & Federolf, P. (2022). Quantitative downhill skiing technique "
        "analysis according to ski instruction curricula: A proof-of-concept study applying principal component "
        "analysis on wearable sensor data. _Frontiers in Bioengineering and Biotechnology, 10_, 1003619. "
        "https://doi.org/10.3389/fbioe.2022.1003619",
        "Martínez, A., Jahnel, R., Buchecker, M., Snyder, C., Brunauer, R., & Stöggl, T. (2019). Development of an "
        "automatic alpine skiing turn detection algorithm based on a simple sensor setup. _Sensors, 19_(4), 902. "
        "https://doi.org/10.3390/s19040902",
        "Vecchiet, R. W. (2025). Skiing posture. _The Ski Education Journal_. "
        "https://skieducationjournal.com/skiing-posture/",
        "Winter, D. A. (2009). _Biomechanics and motor control of human movement_ (4th ed.). Wiley. "
        "https://doi.org/10.1002/9780470549148",
    ]
    for r_ in refs:
        x.append(para(r_, style="References", sz=15, after=16, jc="left", line=228))
    return "".join(x)


def main():
    tmp = Path(tempfile.mkdtemp())
    with zipfile.ZipFile(TEMPLATE) as z:
        z.extractall(tmp)
    doc_p = tmp / "word" / "document.xml"
    rels_p = tmp / "word" / "_rels" / "document.xml.rels"
    doc = doc_p.read_text(encoding="utf-8")
    rels = rels_p.read_text(encoding="utf-8")

    # Vorlagen-Beispielbilder/Formel entfernen, eigene Abbildungen einhängen
    for rid in ["rId12", "rId13", "rId14", "rId15", "rId16"]:
        rels = re.sub(rf'<Relationship Id="{rid}"[^>]*/>', "", rels)
    for f in ["image3.jpeg", "image4.jpeg", "image5.wmf", "image6.jpeg"]:
        (tmp / "word" / "media" / f).unlink(missing_ok=True)
    shutil.rmtree(tmp / "word" / "embeddings", ignore_errors=True)
    figs = {"rIdFig1": "poster_abb1_setup.png", "rIdFig2": "poster_abb2_schwungverlauf.png"}
    for rid, name in figs.items():
        shutil.copy(FIG / name, tmp / "word" / "media" / name)
        rels = rels.replace("</Relationships>",
                            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                            f'relationships/image" Target="media/{name}"/></Relationships>')
    rels_p.write_text(rels, encoding="utf-8")

    # Kopfbereich (einspaltiger Abschnitt) ersetzen, Rest des Body neu aufbauen
    body_start = doc.index("<w:body>") + len("<w:body>")
    paras = list(re.finditer(r"<w:p[ >].*?</w:p>", doc[body_start:], re.S))
    sect_para = next(p_.group(0) for p_ in paras if "<w:sectPr" in p_.group(0))
    end_sect = re.search(r"<w:sectPr(?:(?!<w:sectPr).)*</w:sectPr></w:body>", doc, re.S).group(0)
    head = (para(TITLE, style="berschrift1", sz=None, after=200)
            + para(TEAM, style="Team", sz=None, after=40)
            + para(COURSE, style="Team", sz=None, after=0)
            + sect_para)
    new_doc = doc[:body_start] + head + build_body("rIdFig1", "rIdFig2") + end_sect + "</w:document>"
    new_doc = new_doc.replace("</w:body></w:document></w:document>", "</w:body></w:document>")
    doc_p.write_text(new_doc, encoding="utf-8")

    # docProps-Titel
    core = tmp / "docProps" / "core.xml"
    if core.exists():
        c = core.read_text(encoding="utf-8")
        c = re.sub(r"<dc:title>.*?</dc:title>", f"<dc:title>{escape(TITLE)}</dc:title>", c)
        core.write_text(c, encoding="utf-8")

    OUT.unlink(missing_ok=True)
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(tmp.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(tmp).as_posix())
    shutil.rmtree(tmp)
    print(f"Poster geschrieben: {OUT}")


if __name__ == "__main__":
    main()
