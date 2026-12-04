import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

from openpyxl import load_workbook

from gruppi_lab.config import FontiClasse, senza_reindirizzamenti

_SS = "{urn:schemas-microsoft-com:office:spreadsheet}"
_NOME_EXPORT = re.compile(r"export_([0-9]{8}-[0-9]{4})\.xls", re.IGNORECASE)


@dataclass(frozen=True)
class Studente:
    cognome: str
    nome: str


@dataclass(frozen=True)
class Risposta:
    rispondente: str
    preferenze: tuple[str, ...]
    riga: int = field(default=0, compare=False)


def elenco_piu_recente(cartella: Path, *, file_sincronizzati: bool = False) -> Path:
    export = []
    for percorso in cartella.iterdir():
        match = _NOME_EXPORT.fullmatch(percorso.name)
        if not match or percorso.is_symlink():
            continue
        # I file sincronizzati su Windows possono avere attributi di reparse.
        if not file_sincronizzati and not senza_reindirizzamenti(cartella, percorso):
            continue
        if not percorso.is_file():
            continue
        try:
            data = datetime.strptime(match[1], "%d%m%Y-%H%M")
        except ValueError:
            continue
        export.append((data, percorso.name, percorso))
    if not export:
        raise ValueError("Nessun elenco con nome export_GGMMAAAA-HHMM.xls.")
    return max(export)[2]


def _riga_xml(riga: ElementTree.Element) -> list[str]:
    valori = []
    for cella in riga.findall(f"{_SS}Cell"):
        indice = int(cella.get(f"{_SS}Index", len(valori) + 1))
        valori.extend([""] * (indice - len(valori) - 1))
        valori.append(cella.findtext(f"{_SS}Data", "").strip())
    return valori


def _indici(intestazioni: tuple | list, colonne: tuple[str, ...]) -> tuple[int, ...]:
    for colonna in colonne:
        if intestazioni.count(colonna) != 1:
            raise ValueError(f"Intestazione assente o duplicata: {colonna}.")
    return tuple(intestazioni.index(colonna) for colonna in colonne)


def leggi_elenco(percorso: Path, fonti: FontiClasse) -> list[Studente]:
    radice = ElementTree.parse(percorso).getroot()
    fogli = radice.findall(f"{_SS}Worksheet")
    for foglio in fogli:
        if foglio.get(f"{_SS}Name") == fonti.foglio_elenco:
            break
    else:
        raise ValueError(f"Foglio elenco assente: {fonti.foglio_elenco}.")
    righe = iter(foglio.findall(f"{_SS}Table/{_SS}Row"))
    prima_riga = next(righe, None)
    if prima_riga is None:
        raise ValueError("Il foglio elenco è vuoto.")
    classe, cognome, nome = _indici(
        _riga_xml(prima_riga),
        (fonti.colonna_classe, fonti.colonna_cognome, fonti.colonna_nome),
    )
    studenti = []
    for numero, riga in enumerate(righe, start=2):
        valori = _riga_xml(riga)
        if len(valori) <= classe or valori[classe] != fonti.etichetta_elenco:
            continue
        if len(valori) <= max(cognome, nome) or not (valori[cognome] and valori[nome]):
            raise ValueError(f"Cognome o nome mancante alla riga {numero} dell’elenco.")
        studenti.append(Studente(valori[cognome], valori[nome]))
    return studenti


def leggi_sondaggio(fonti: FontiClasse) -> list[Risposta]:
    libro = load_workbook(
        fonti.sondaggio, read_only=True, data_only=True, keep_links=False
    )
    try:
        if fonti.foglio_sondaggio not in libro.sheetnames:
            raise ValueError(f"Foglio sondaggio assente: {fonti.foglio_sondaggio}.")
        righe = libro[fonti.foglio_sondaggio].values
        nome, preferenze = _indici(
            next(righe, ()), (fonti.colonna_rispondente, fonti.colonna_preferenze)
        )
        risposte = []
        for numero, riga in enumerate(righe, start=2):
            rispondente = str(riga[nome] or "").strip()
            scelte = tuple(
                scelta
                for valore in str(riga[preferenze] or "").split(";")
                if (scelta := valore.strip())
            )
            if not rispondente and not scelte:
                continue
            if not rispondente or len(scelte) > 3:
                raise ValueError(
                    f"Risposta non valida alla riga {numero} del sondaggio."
                )
            risposte.append(Risposta(rispondente, scelte, riga=numero))
        return risposte
    finally:
        libro.close()
