from collections import defaultdict
from dataclasses import dataclass
from unicodedata import normalize

from gruppi_lab.lettori import Risposta, Studente

type Coppia = tuple[int, int]
_APOSTROFI = str.maketrans({"’": "'", "‘": "'", "ʼ": "'"})


@dataclass(frozen=True)
class Preferenze:
    reciproche: tuple[Coppia, ...] = ()
    unidirezionali: tuple[Coppia, ...] = ()


@dataclass(frozen=True)
class Anomalia:
    riga: int
    motivo: str


@dataclass(frozen=True)
class Abbinamento:
    preferenze: Preferenze
    rispondenti: int
    studenti_ambigui: int
    anomalie: tuple[Anomalia, ...]


def _chiave(testo: str) -> str:
    return " ".join(normalize("NFC", testo).translate(_APOSTROFI).casefold().split())


def abbina(studenti: list[Studente], risposte: list[Risposta]) -> Abbinamento:
    per_rispondente = defaultdict(list)
    per_scelta = defaultdict(list)
    for indice, studente in enumerate(studenti):
        per_rispondente[_chiave(f"{studente.cognome} {studente.nome}")].append(indice)
        per_scelta[_chiave(f"{studente.nome} {studente.cognome}")].append(indice)

    studenti_ambigui = {
        indice
        for registro in (per_rispondente, per_scelta)
        for indici in registro.values()
        if len(indici) > 1
        for indice in indici
    }
    anomalie = []
    selezionate = {}
    for numero, risposta in enumerate(risposte, start=2):
        riga = risposta.riga or numero
        indici = per_rispondente.get(_chiave(risposta.rispondente), [])
        if len(indici) != 1:
            motivo = (
                "rispondente ambiguo" if indici else "rispondente assente dall’elenco"
            )
            anomalie.append(Anomalia(riga, motivo))
            continue
        (origine,) = indici
        if origine in selezionate:
            riga_precedente, _ = selezionate[origine]
            anomalie.append(
                Anomalia(riga_precedente, "risposta sostituita da una successiva")
            )
        selezionate[origine] = (riga, risposta.preferenze)

    archi = set()
    for origine, (riga, scelte) in selezionate.items():
        for scelta in scelte:
            indici = per_scelta.get(_chiave(scelta), [])
            if len(indici) != 1:
                motivo = "scelta ambigua" if indici else "scelta assente dall’elenco"
                anomalie.append(Anomalia(riga, motivo))
                continue
            (destinazione,) = indici
            arco = (origine, destinazione)
            if origine == destinazione:
                anomalie.append(Anomalia(riga, "auto-preferenza"))
            elif arco in archi:
                anomalie.append(Anomalia(riga, "scelta ripetuta"))
            else:
                archi.add(arco)

    reciproche = []
    unidirezionali = []
    for a, b in sorted(archi):
        if (b, a) not in archi:
            unidirezionali.append((a, b))
        elif a < b:
            reciproche.append((a, b))
    return Abbinamento(
        Preferenze(tuple(reciproche), tuple(unidirezionali)),
        len(selezionate),
        len(studenti_ambigui),
        tuple(sorted(anomalie, key=lambda anomalia: anomalia.riga)),
    )
