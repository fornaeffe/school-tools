"""Ricrea i soli input sintetici in dev/ con un seed riproducibile."""

from argparse import ArgumentParser
from datetime import datetime, timedelta
from itertools import product
from pathlib import Path
from random import Random
from xml.etree import ElementTree as ET

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from gruppi_lab.config import FontiClasse, carica_config, senza_reindirizzamenti
from gruppi_lab.lettori import Studente

_CLASSI = {"2F": (26, 3), "3A": (28, 4), "4B": (25, 2), "5C": (30, 5)}
_NOMI = (
    "Ada",
    "Agata",
    "Aisha",
    "Alba",
    "Anna Sofia",
    "Arianna",
    "Cecilia",
    "Chiara",
    "Elia",
    "Elisa",
    "Emma",
    "Eva",
    "Gabriele",
    "Giada",
    "Gioele",
    "Giulia",
    "Irene",
    "Ismaël",
    "Lara",
    "Lea",
    "Leo",
    "Liam",
    "Luca",
    "Ludovico",
    "Malik",
    "Maria Teresa",
    "Marta",
    "Matilde",
    "Michele",
    "Nicolò",
    "Noemi",
    "Olivia",
    "Rachele",
    "Samira",
    "Sofia",
    "Tommaso",
    "Viola",
    "Yara",
    "Zeno",
)
_COGNOMI = (
    "Alberti",
    "Amari",
    "Bardi",
    "Brunetti",
    "Caruso",
    "Costa",
    "D'Amico",
    "De Luca",
    "Del Moro",
    "Fabbri",
    "Ferri",
    "Fiore",
    "Fontana",
    "Gallo",
    "Greco",
    "Leoni",
    "Lizzi",
    "Longhi",
    "Mancini",
    "Marinò",
    "Moretti",
    "Neri",
    "Orsini",
    "Pace",
    "Parisi",
    "Perri",
    "Riva",
    "Romano",
    "Sanna",
    "Serra",
    "Valli",
    "Venturi",
)
_TRASFERITO = Studente("ALBAVIVA", "ISA")
_SS = "urn:schemas-microsoft-com:office:spreadsheet"
type RispostaSintetica = tuple[str, list[str]]


def _scrivi_elenco(
    percorso: Path, fonti: FontiClasse, classi: dict[str, list[Studente]]
) -> None:
    libro = ET.Element("Workbook", {"xmlns": _SS, "xmlns:ss": _SS})
    foglio = ET.SubElement(libro, "Worksheet", {"ss:Name": fonti.foglio_elenco})
    tabella = ET.SubElement(foglio, "Table")
    righe = [(fonti.colonna_classe, fonti.colonna_cognome, fonti.colonna_nome)]
    for classe, studenti in classi.items():
        etichetta = carica_config(classe).etichetta_elenco
        for s in sorted(
            studenti, key=lambda studente: (studente.cognome, studente.nome)
        ):
            righe.append((etichetta, s.cognome, s.nome))
    for valori in righe:
        riga = ET.SubElement(tabella, "Row")
        for valore in valori:
            cella = ET.SubElement(riga, "Cell")
            ET.SubElement(cella, "Data", {"ss:Type": "String"}).text = valore
    ET.ElementTree(libro).write(percorso, encoding="UTF-8", xml_declaration=True)


def _nome_scelta(studente: Studente) -> str:
    return f"{studente.nome.title()} {studente.cognome.title()}".replace("'", "’")


def _nome_rispondente(studente: Studente) -> str:
    return f"{studente.cognome} {studente.nome}"


def _risposte(
    classe: str, studenti: list[Studente], fuori_classe: Studente, casuale: Random
) -> list[RispostaSintetica]:
    dimensione, assenti = _CLASSI[classe]
    base = 4 if classe == "3A" else 5
    risposte = []
    # Gli ultimi studenti sono meno integrati e alcuni non compilano il form.
    attivi = dimensione - assenti
    for indice, studente in enumerate(studenti[:attivi]):
        inizio = indice // base * base
        amici = set(range(inizio, min(inizio + base, dimensione))) - {indice}
        disponibili = set(range(dimensione)) - {indice}
        numero = casuale.choices((0, 1, 2, 3), weights=(1, 3, 5, 11))[0]
        scelte = []
        for _ in range(numero):
            if classe == "3A" and 0 in disponibili and casuale.random() < 0.52:
                scelto = 0
            elif amici and casuale.random() < 0.8:
                scelto = casuale.choice(sorted(amici))
            else:
                scelto = casuale.choice(sorted(disponibili))
            scelte.append(_nome_scelta(studenti[scelto]))
            disponibili.remove(scelto)
            amici.discard(scelto)
        risposte.append((_nome_rispondente(studente), scelte))

    if classe == "2F":
        nome = (
            _nome_rispondente(studenti[0]).lower().replace(" ", "  ").replace("'", "’")
        )
        scelta = _nome_scelta(studenti[1])
        risposte[0] = (nome, [scelta, scelta, _nome_scelta(studenti[0])])
        risposte[1] = (
            risposte[1][0],
            [_nome_scelta(studenti[0]), _nome_scelta(fuori_classe)],
        )
        risposte.append((_nome_rispondente(_TRASFERITO), [scelta]))
    if classe == "4B":
        risposte[2] = (risposte[2][0], [_nome_scelta(studenti[0])])

    casuale.shuffle(risposte)
    if classe == "5C":
        risposte.append((_nome_rispondente(studenti[2]), [_nome_scelta(studenti[3])]))
        risposte.append((_nome_rispondente(studenti[4]), []))
    return risposte


def _scrivi_sondaggio(fonti: FontiClasse, risposte: list[RispostaSintetica]) -> None:
    libro = Workbook()
    libro.properties.creator = "Dati sintetici"
    foglio = libro.active
    foglio.title = fonti.foglio_sondaggio
    foglio.append(
        [
            "ID",
            "Ora di inizio",
            "Ora di completamento",
            "Posta elettronica",
            fonti.colonna_rispondente,
            fonti.colonna_preferenze,
        ]
    )
    foglio.freeze_panes = "A2"
    for cella in foglio[1]:
        cella.font = Font(bold=True)
    for colonna, larghezza in zip("ABCDEF", (6, 23, 23, 22, 32, 90), strict=True):
        foglio.column_dimensions[colonna].width = larghezza
    foglio["F1"].alignment = Alignment(wrap_text=True)
    foglio.row_dimensions[1].height = 30
    for indice, (nome, scelte) in enumerate(risposte, start=1):
        inizio = datetime(2026, 12, 3, 14) + timedelta(minutes=3 * indice)
        foglio.append(
            [
                indice,
                inizio,
                inizio + timedelta(seconds=40),
                None,
                nome,
                "; ".join(scelte) + ";" if scelte else None,
            ]
        )
    libro.save(fonti.sondaggio)
    libro.close()


def genera(seed: int) -> None:
    progetto = Path.cwd()
    elenco = progetto / "dev" / "elenchi-studenti" / "simulazione"
    sondaggi = progetto / "dev" / "sondaggi" / "simulazione"
    precedente = elenco / "export_15102026-0900.xls"
    attuale = elenco / "export_04122026-0830.xls"
    fonti = {classe: carica_config(classe) for classe in _CLASSI}
    for classe, fonte in fonti.items():
        if fonte.elenco != elenco or fonte.sondaggio != sondaggi / f"{classe}.xlsx":
            raise ValueError(
                "Il generatore richiede le cartelle di simulazione in dev/."
            )
    if not all(
        senza_reindirizzamenti(progetto, file) for file in (precedente, attuale)
    ):
        raise ValueError("Usa la cartella locale dev/elenchi-studenti/simulazione/.")
    elenco.mkdir(exist_ok=True, parents=True)
    sondaggi.mkdir(exist_ok=True, parents=True)

    casuale = Random(seed)
    esempi = {
        "2F": [Studente("D'AMICO", "MARIA TERESA"), Studente("DE LUCA", "NICOLÒ")],
        "4B": [Studente("VALLI", "EVA")] * 2,
    }
    usati = {s for lista in esempi.values() for s in lista}
    campionario = [
        studente
        for cognome, nome in product(_COGNOMI, _NOMI)
        if (studente := Studente(cognome.upper(), nome.upper())) not in usati
    ]
    casuale.shuffle(campionario)
    classi = {
        classe: esempi.get(classe, [])
        + [campionario.pop() for _ in range(dimensione - len(esempi.get(classe, [])))]
        for classe, (dimensione, _) in _CLASSI.items()
    }
    archivio = {**classi, "2F": [*classi["2F"][:-1], _TRASFERITO]}
    _scrivi_elenco(precedente, fonti["2F"], archivio)
    _scrivi_elenco(attuale, fonti["2F"], classi)
    for classe, studenti in classi.items():
        risposte = _risposte(classe, studenti, classi["3A"][1], casuale)
        _scrivi_sondaggio(fonti[classe], risposte)
        print(
            f"{classe} | Studenti: {len(studenti)} | Righe sondaggio: {len(risposte)}"
        )


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    genera(args.seed)
