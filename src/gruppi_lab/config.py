import tomllib
from dataclasses import dataclass
from pathlib import Path
from stat import FILE_ATTRIBUTE_REPARSE_POINT, S_ISLNK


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


def _leggi_config() -> tuple[Path, dict]:
    radice = Path.cwd() / "dev"
    file_config = radice / "config.toml"
    if not senza_reindirizzamenti(radice.parent, file_config):
        raise ValueError("Usa il file di configurazione locale dev/config.toml.")
    with file_config.open("rb") as file:
        return radice, tomllib.load(file)


def classi_configurate() -> tuple[str, ...]:
    _, config = _leggi_config()
    return tuple(sorted(config["classi"]))


def carica_config(classe: str) -> FontiClasse:
    radice, config = _leggi_config()
    classi = config["classi"]
    if classe not in classi:
        raise ValueError(
            "Classe non configurata. Usa `gruppi classi` per vedere le classi."
        )
    elenco = config["elenco"]
    sondaggi = config["sondaggi"]
    dati_classe = classi[classe]
    return FontiClasse(
        elenco=_percorso_dev(radice, elenco["cartella"], "elenchi-studenti"),
        foglio_elenco=elenco["foglio"],
        colonna_classe=elenco["colonna_classe"],
        colonna_cognome=elenco["colonna_cognome"],
        colonna_nome=elenco["colonna_nome"],
        etichetta_elenco=dati_classe["etichetta_elenco"],
        sondaggio=_percorso_dev(radice, dati_classe["sondaggio"], "sondaggi"),
        foglio_sondaggio=sondaggi["foglio"],
        colonna_rispondente=sondaggi["colonna_nome"],
        colonna_preferenze=sondaggi["colonna_preferenze"],
    )
