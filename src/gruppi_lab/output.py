import json
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from gruppi_lab.abbinamento import Abbinamento
from gruppi_lab.config import senza_reindirizzamenti
from gruppi_lab.lettori import Studente
from gruppi_lab.ottimizzatore import Assegnazione


def diagnostica(abbinamento: Abbinamento, iscritti: int) -> list[str]:
    righe_per_motivo = defaultdict(list)
    for anomalia in abbinamento.anomalie:
        righe_per_motivo[anomalia.motivo].append(anomalia.riga)

    righe = [
        (
            f"Rispondenti abbinati: {abbinamento.rispondenti} | "
            f"Senza risposta abbinata: {iscritti - abbinamento.rispondenti}"
        )
    ]
    if abbinamento.studenti_ambigui:
        righe.append(
            f"Studenti con chiavi ambigue nell’elenco: {abbinamento.studenti_ambigui}"
        )
    for motivo, numeri in righe_per_motivo.items():
        riferimenti = ", ".join(map(str, sorted(set(numeri))))
        righe.append(
            f"{motivo.capitalize()}: {len(numeri)} (righe sondaggio {riferimenti})"
        )
    return righe


def nomi_per_gruppo(
    studenti: list[Studente], assegnazione: Assegnazione
) -> list[list[Studente]]:
    return [
        sorted(
            (studenti[i] for i in gruppo),
            key=lambda s: (s.cognome.casefold(), s.nome.casefold()),
        )
        for gruppo in assegnazione.gruppi
    ]


def formatta_gruppi(classe: str, gruppi: list[list[Studente]]) -> str:
    sezioni = [f"{classe} – Gruppi di laboratorio"]
    for i, gruppo in enumerate(gruppi, start=1):
        righe = [f"Gruppo {i}", *(f"{s.cognome} {s.nome}" for s in gruppo)]
        sezioni.append("\n".join(righe))
    return "\n\n".join(sezioni) + "\n"


def salva_risultati(
    classe: str,
    elenco: Path,
    gruppi: list[list[Studente]],
    testo: str,
    assegnazione: Assegnazione,
    abbinamento: Abbinamento,
) -> Path:
    progetto = Path.cwd()
    destinazione = progetto / "dev" / "risultati"
    if not senza_reindirizzamenti(progetto, destinazione):
        raise ValueError("Usa la cartella locale dev/risultati/.")
    destinazione.mkdir(exist_ok=True)
    totale = sum(map(len, gruppi))
    ora = datetime.now()
    dati = {
        "classe": classe,
        "generato_il": ora.isoformat(timespec="seconds"),
        "elenco": elenco.name,
        "studenti": totale,
        "rispondenti_abbinati": abbinamento.rispondenti,
        "studenti_con_chiavi_ambigue": abbinamento.studenti_ambigui,
        "anomalie_sondaggio": [asdict(a) for a in abbinamento.anomalie],
        "seed": assegnazione.seed,
        "fase_incompleta": assegnazione.fase_incompleta,
        "sorteggio": assegnazione.sorteggio,
        "reciproche": {
            "soddisfatte": assegnazione.reciproche,
            "totali": len(abbinamento.preferenze.reciproche),
        },
        "unidirezionali": {
            "soddisfatte": assegnazione.unidirezionali,
            "totali": len(abbinamento.preferenze.unidirezionali),
        },
        "gruppi": [[asdict(studente) for studente in gruppo] for gruppo in gruppi],
    }
    finale = destinazione / f"{ora:%Y-%m-%d_%H%M%S}_{uuid4().hex[:8]}"
    with TemporaryDirectory(dir=destinazione) as provvisoria:
        cartella = Path(provvisoria)
        (cartella / "gruppi.txt").write_text(testo, encoding="utf-8")
        (cartella / "riepilogo.json").write_text(
            json.dumps(dati, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        cartella.rename(finale)
    return finale.relative_to(progetto)
