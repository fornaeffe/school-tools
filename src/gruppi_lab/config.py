import tomllib
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from stat import FILE_ATTRIBUTE_REPARSE_POINT, S_ISLNK

from gruppi_lab.errori import contesto_file


class Ambiente(StrEnum):
    DEV = "dev"
    PROD = "prod"


@dataclass(frozen=True)
class FontiClasse:
    elenco: Path
    foglio_elenco: str
    colonna_classe: str
    colonna_cognome: str
    colonna_nome: str
    etichetta_elenco: str
    sondaggio: Path
    foglio_sondaggio: str
    colonna_rispondente: str
    colonna_preferenze: str
    risultati: Path


def senza_reindirizzamenti(radice: Path, percorso: Path) -> bool:
    corrente = radice
    for parte in percorso.relative_to(radice).parts:
        corrente /= parte
        try:
            stato = corrente.lstat()
        except FileNotFoundError:
            return True
        if S_ISLNK(stato.st_mode) or (
            getattr(stato, "st_file_attributes", 0) & FILE_ATTRIBUTE_REPARSE_POINT
        ):
            return False
    return True


def _percorso_dev(radice: Path, valore: str, cartella: str) -> Path:
    base = radice / cartella
    percorso = radice / valore
    if (
        not percorso.is_relative_to(base)
        or ".." in percorso.parts
        or not senza_reindirizzamenti(radice.parent, percorso)
    ):
        raise ValueError(f"Usa un percorso locale in dev/{cartella}/.")
    return percorso


def _percorso_prod(progetto: Path, percorso: Path) -> Path:
    risolto = percorso.resolve()
    if risolto.is_relative_to(progetto.resolve()):
        raise ValueError("I percorsi di produzione devono essere esterni al worktree.")
    return risolto


def _leggi_config(ambiente: Ambiente, file_config: Path | None) -> tuple[Path, dict]:
    progetto = Path.cwd()
    if ambiente == Ambiente.PROD:
        if file_config is None:
            raise ValueError(
                "Con --env prod indica la configurazione privata con --config."
            )
        percorso = _percorso_prod(progetto, file_config)
    else:
        if file_config is not None:
            raise ValueError("Per usare --config specifica anche --env prod.")
        percorso = progetto / "dev" / "config.toml"
        if not senza_reindirizzamenti(progetto, percorso):
            raise ValueError("Usa il file di configurazione locale dev/config.toml.")
    with (
        contesto_file("Lettura della configurazione TOML"),
        percorso.open("rb") as file,
    ):
        config = tomllib.load(file)
    if not isinstance(config.get("classi"), dict):
        raise TypeError(
            "Nel file TOML serve una sezione [classi] con le classi configurate."
        )
    return percorso.parent, config


def classi_configurate(
    *, ambiente: Ambiente = Ambiente.DEV, file_config: Path | None = None
) -> tuple[str, ...]:
    _, config = _leggi_config(ambiente, file_config)
    return tuple(sorted(config["classi"]))


def carica_config(
    classe: str, *, ambiente: Ambiente = Ambiente.DEV, file_config: Path | None = None
) -> FontiClasse:
    radice, config = _leggi_config(ambiente, file_config)
    classi = config["classi"]
    if classe not in classi:
        raise ValueError(
            "Classe non configurata. Usa `gruppi classi` con le stesse opzioni per vedere le classi."
        )
    elenco = config["elenco"]
    sondaggi = config["sondaggi"]
    dati_classe = classi[classe]
    if ambiente == Ambiente.PROD:
        progetto = Path.cwd()
        percorso_elenco = _percorso_prod(progetto, radice / elenco["cartella"])
        percorso_sondaggio = _percorso_prod(progetto, radice / dati_classe["sondaggio"])
        sezione_risultati = config.get("risultati", {})
        if not isinstance(sezione_risultati, dict):
            raise ValueError(
                "Definisci la cartella di esportazione nella sezione [risultati]."
            )
        cartella_risultati = sezione_risultati.get("cartella", "risultati")
        risultati = _percorso_prod(progetto, radice / cartella_risultati)
    else:
        percorso_elenco = _percorso_dev(radice, elenco["cartella"], "elenchi-studenti")
        percorso_sondaggio = _percorso_dev(radice, dati_classe["sondaggio"], "sondaggi")
        risultati = radice / "risultati"
    return FontiClasse(
        elenco=percorso_elenco,
        foglio_elenco=elenco["foglio"],
        colonna_classe=elenco["colonna_classe"],
        colonna_cognome=elenco["colonna_cognome"],
        colonna_nome=elenco["colonna_nome"],
        etichetta_elenco=dati_classe["etichetta_elenco"],
        sondaggio=percorso_sondaggio,
        foglio_sondaggio=sondaggi["foglio"],
        colonna_rispondente=sondaggi["colonna_nome"],
        colonna_preferenze=(
            dati_classe["colonna_preferenze"]
            if "colonna_preferenze" in dati_classe
            else sondaggi["colonna_preferenze"]
        ),
        risultati=risultati,
    )
