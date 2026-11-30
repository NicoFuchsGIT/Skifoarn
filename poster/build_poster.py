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
BODY_SZ = 22                     # 11 pt (wie Entwurf v3)
FH_BLUE = "00659C"

TITLE = "Der/die ideale Skifahrer*in – Technikprofil aus drei Inertialsensoren"
TEAM = "Vincent Pflug, Nico Fuchs, Kilian Chalmers, Luisa Przibylla"
COURSE = "Sportgerätepraxis: Theorie, Anwendung, Analyse – BHF 5"


# ----------------------------------------------------------------------------- Zahlen
def de(x, nd=1):
    return f"{x:,.{nd}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def load_numbers():
    turns = pd.read_csv(RES / "kennwerte_schwung.csv")
    trials = pd.read_csv(RES / "kennwerte_lauf.csv")
    trials["sym_duration_abs"] = trials["sym_duration_pct"].abs()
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
    """Mini-Markup: **fett**, _kursiv_, ^hoch^, ~tief~."""
    out = []
    for tok in re.split(r"(\*\*.+?\*\*|_.+?_|\^.+?\^|~.+?~)", text):
        if not tok:
            continue
        if tok.startswith("**"):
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


def para(text="", style=None, jc=None, sz=BODY_SZ, after=70, before=None, keep_next=False, line=266, color=None):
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
    return (f'<w:p><w:pPr><w:pStyle w:val="FormatvorlageAufzhlungen1"/><w:spacing w:after="30" w:line="266" w:lineRule="auto"/>'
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
    def r(t, sty=None):
        rp = f'<m:rPr><m:sty m:val="{sty}"/></m:rPr>' if sty else ""
        return f'<m:r>{rp}<m:t xml:space="preserve">{escape(t)}</m:t></m:r>'

    def sub(base, s):
        return f"<m:sSub><m:e>{r(base)}</m:e><m:sub>{r(s, 'p')}</m:sub></m:sSub>"

    math = (f'<m:oMathPara><m:oMath>{r("Δ")}{sub("P", "rel")}{r(" = ")}'
            f'<m:f><m:num>{sub("P", "i")}{r(" − ")}{sub("P", "Profi")}</m:num><m:den>{sub("P", "Profi")}</m:den></m:f>'
            f'{r(" · 100 %")}</m:oMath></m:oMathPara>')
    nb = '<w:{0} w:val="none" w:sz="0" w:space="0" w:color="auto"/>'
    borders = "".join(nb.format(b) for b in ["top", "left", "bottom", "right", "insideH", "insideV"])
    return (f'<w:tbl><w:tblPr><w:tblW w:w="{COL_TWIPS}" w:type="dxa"/><w:tblBorders>{borders}</w:tblBorders>'
            f'<w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid><w:gridCol w:w="{COL_TWIPS - 800}"/><w:gridCol w:w="800"/></w:tblGrid>'
            f'<w:tr><w:tc><w:tcPr><w:tcW w:w="{COL_TWIPS - 800}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="40" w:after="40"/><w:jc w:val="center"/></w:pPr>{math}</w:p></w:tc>'
            f'<w:tc><w:tcPr><w:tcW w:w="800" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
            f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/><w:jc w:val="right"/></w:pPr>{run("(1)", sz=BODY_SZ)}</w:p></w:tc></w:tr></w:tbl>')


# ----------------------------------------------------------------------------- Inhalt
def build_body(rid_fig1, rid_fig2):
    turns, trials, t, p = load_numbers()
    A, G, P = "Anfänger", "Gut", "Profi"

    def m(df, key, lv):
        return df.loc[lv, (key, "mean")]

    rt = {lv: m(p, "run_time_s", lv) for lv in (A, G, P)}
    cv = {lv: m(p, "turn_dur_cv_pct", lv) for lv in (A, G, P)}
    sym = {lv: m(p, "sym_duration_abs", lv) for lv in (A, G, P)}
    rot = {lv: m(t, "sternum_rot_ratio", lv) for lv in (A, G, P)}
    lag = {lv: m(p, "sternum_yaw_lag_ms", lv) for lv in (A, G, P)}
    inc = {lv: m(t, "incl_shank_deg", lv) for lv in (A, G, P)}
    kn = {lv: m(t, "knee_range_deg", lv) for lv in (A, G, P)}
    err = {lv: m(p, "sternum_only_edgechange_err_s", lv) for lv in (A, G, P)}
    n_turns = len(turns)
    faster = (1 - rt[P] / rt[A]) * 100

    x = []
    # ---------------- Einleitung
    x.append(heading("Einleitung"))
    x.append(para(
        "Gute Skitechnik zeigt sich in einem ruhigen Oberkörper, rhythmischen Schwüngen und aktiver Beinarbeit "
        "(Bon et al., 2021). Lehrplan-Elemente wie Kippen oder Rotation lassen sich mit Inertialsensoren (IMUs) "
        "quantifizieren (Debertin et al., 2022); schon ein Sensor am Skischuh erkennt Schwungwechsel und ist "
        "als Smartphone-App umsetzbar (Martínez et al., 2019).", jc="both"))
    x.append(para(
        "**Ziel:** (1) den/die ideale*n Skifahrer*in über IMU-Kennwerte charakterisieren, (2) eine einfache "
        "Strategie ableiten, um Defizite per Smartphone zu erkennen und gezielt zu trainieren.", jc="both"))

    # ---------------- Methoden
    x.append(heading("Methoden"))
    x.append(para(
        "Drei Personen (Anfänger*in, gute*r Fahrer*in, Profi; eigene Ausrüstung) fuhren je drei Läufe (Profi "
        "vier) auf einem symmetrischen Kurs mit sechs Schwüngen (Abbildung 1). Drei Movella-DOT-IMUs (120 Hz) "
        "saßen an Sternum, rechtem Oberschenkel und rechtem Skischuh.", jc="both"))
    x.append(image(rid_fig1, FIG / "poster_abb1_setup.png"))
    x.append(caption("Abbildung 1: (a) Sensorplatzierung; (b) Kurs mit sechs Schwüngen (R/L = rechts/links); "
                     "der Bremsschwung wurde nicht ausgewertet."))
    x.append(para(
        "**Auswertung (Python):** Bereinigung; Orientierung als Quaternion aus der Sensorfusion (geprüft am "
        "Schwerkraftvektor, < 2,5°); Schwungerkennung über die Gierrate des Skischuhs; Kennwerte je Schwung "
        f"(n = {n_turns}) und Abweichung zum Profi (Gl. 1).", jc="both"))
    x.append(equation())

    # ---------------- Ergebnisse
    x.append(heading("Ergebnisse"))
    x.append(para(
        f"Der Profi fuhr {de(faster, 0)} % schneller als der/die Anfänger*in, gleichmäßiger und nahezu "
        f"symmetrisch; bei den anderen dauerten Linksschwünge {de(sym[A], 0)}–{de(sym[G], 0)} % länger "
        "(Tabelle 1).", jc="both"))
    x.append(para(
        f"Am deutlichsten unterscheidet sich die **Rumpfrotation** (Abbildung 2): Beim Profi dreht der Rumpf nur "
        f"zu {de(rot[P] * 100, 0)} % mit und folgt dem Ski um {de(lag[P], 0)} ms; bei den anderen dreht er zu "
        f"{de(rot[G] * 100, 0)}–{de(rot[A] * 100, 0)} % mit und eilt um {de(-lag[A], 0)}–{de(-lag[G], 0)} ms "
        f"voraus – der Schwung wird über den Oberkörper eingeleitet. Der Profi kantete zudem stärker "
        f"({de(inc[P], 0)}° vs. {de(inc[G], 0)}–{de(inc[A], 0)}°) und nutzte den doppelten Kniebewegungsumfang.",
        jc="both"))

    # Tabelle 1
    def fmt(key, df, lv, nd, absval=False):
        v = m(df, key, lv)
        return de(abs(v) if absval else v, nd)

    def dp(key, df, lv, nd, absval=False):
        v = m(df, key, lv)
        ref = m(df, key, P)
        if absval:
            v, ref = abs(v), abs(ref)
        d = (v - ref) / ref * 100
        return f"{de(v, nd)} ({'+' if d >= 0 else '−'}{de(abs(d), 0)} %)"

    spec = [  # Label, key, df, nd, Sensor, ideal
        ("Laufzeit Schwung 1–6 [s]", "run_time_s", p, 1, "St", "↓"),
        ("Rhythmus: CV Dauer [%]", "turn_dur_cv_pct", p, 0, "St", "↓"),
        ("Asymmetrie L/R [%]", "sym_duration_abs", p, 0, "St", "↓"),
        ("Rotation Rumpf/Ski [–]", "sternum_rot_ratio", t, 2, "St+US", "↓"),
        ("Kantwinkel US [°]", "incl_shank_deg", t, 0, "US", "↑"),
        ("Kniebewegung [°]", "knee_range_deg", t, 0, "OS+US", "↑"),
    ]
    rows = []
    for lab, key, df, nd, sens, ideal in spec:
        rows.append([lab, dp(key, df, A, nd), dp(key, df, G, nd),
                     f"{fmt(key, df, P, nd)} ± {de(df.loc[P, (key, 'std')], nd)}", ideal, sens])
    rows.insert(4, ["Phase Rumpf vs. Ski [ms]", f"{de(lag[A], 0)} (voraus)", f"{de(lag[G], 0)} (voraus)",
                    f"+{de(lag[P], 0)} (nach)", "nach", "St+US"])
    x.append(para("Tabelle 1: Technikprofil – Mittelwert (ΔP~rel~ nach Gl. 1), Profi ± SD. St = Sternum, "
                  "OS = Oberschenkel, US = Skischuh.",
                  style="Beschriftung", sz=None, after=60, keep_next=True))
    x.append(table(["Kennwert", "Anfänger*in", "Gut", "Profi", "Ideal", "Sensor"], rows,
                   [2050, 1260, 1260, 1150, 512, 700], sz=16,
                   jcs=["left", "center", "center", "center", "center", "center"]))
    x.append(para("", after=40, line=None))
    x.append(image(rid_fig2, FIG / "poster_abb2_schwungverlauf.png"))
    x.append(caption("Abbildung 2: Mittlerer Schwungverlauf (± SD; 0/100 % = Kantenwechsel; + = kurveninnen; "
                     "Gierrate = Drehung um die Lotrechte)."))

    # ---------------- Diskussion
    x.append(heading("Diskussion"))
    x.append(para("**Der/die ideale Skifahrer*in** zeigt in unseren Daten:", jc="both", after=30))
    for b in [
        "**ruhigen Oberkörper**, der dem Ski folgt (Debertin et al., 2022);",
        "**konstanten, symmetrischen Rhythmus;**",
        "**hohe Kantwinkel mit Angulation;**",
        "**aktive Beinarbeit** – Haltung statt Position (Vecchiet, 2025).",
    ]:
        x.append(bullet(b))
    x.append(para(
        "Der/die gute Fahrer*in fuhr gleitend mit kleinen Kantwinkeln, zeigte aber Rotation und Asymmetrie wie "
        "der/die Anfänger*in – bei symmetrischem Kurs ein Hinweis auf eine Schwäche im Linksschwung.",
        jc="both", before=50))
    x.append(para(
        "**Smartphone-Strategie:** Ein Smartphone in der Brusttasche ersetzt den Sternum-Sensor (gleiche "
        f"Sensortypen), der Kantenwechsel allein auf {de(err[P], 2)}–{de(err[G], 2)} s genau fand; Rotation "
        "und Kantwinkel erfordern zusätzlich einen Schuhsensor. "
        "Ablauf: Messen → Erkennen → Vergleichen (ΔP~rel~) → Üben → Kontrollieren (Tabelle 2).", jc="both"))
    x.append(para("Tabelle 2: Defizite, Erkennung und Training (Schwellen aus dieser Messung).",
                  style="Beschriftung", sz=None, after=60, keep_next=True))
    strat = [
        ["Rumpfrotation (A, G)", "Brust + Schuh: Rotation > 0,5", "Stöcke quer halten; Signalton"],
        ["Rhythmus/Symmetrie (A, G)", "Brust: CV > 20 %, L/R > 15 %", "Metronom; Außenski-Übungen"],
        ["Steife Beine (A, G)", "OS + Schuh: Knie < 20°", "Hoch-Tief-Bewegung, Wellenbahn"],
        ["Wenig Aufkanten (G)", "Schuh: Kantwinkel < 25°", "Carving-Spuren, Knie nach innen"],
    ]
    x.append(table(["Defizit", "Erkennung", "Training / Feedback"], strat,
                   [2100, 2332, 2500], sz=16))
    x.append(para(
        "**Limitationen:** n = 1 je Stufe, eigene Ausrüstung – Schwellen sind Orientierungswerte.",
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
    ]
    for r_ in refs:
        x.append(para(r_, style="References", sz=None, after=30, jc="left", line=240))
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
