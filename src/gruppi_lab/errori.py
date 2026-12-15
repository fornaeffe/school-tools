from contextlib import contextmanager
from xml.etree.ElementTree import ParseError
from xml.parsers.expat import ErrorString
from zipfile import BadZipFile

from openpyxl.utils.exceptions import InvalidFileException


def descrivi_errore(errore: Exception) -> str:
    """Descrive la causa senza includere percorsi o contenuti dei documenti."""
    tipo = type(errore).__name__
    if isinstance(errore, ParseError):
        riga, colonna = errore.position
        return (
            f"{tipo}: XML non valido, riga {riga}, colonna {colonna}: "
            f"{ErrorString(errore.code)}."
        )
    if isinstance(errore, BadZipFile):
        return (
            f"{tipo}: archivio Excel .xlsx non valido o danneggiato. "
            "Verifica il formato effettivo del sondaggio ed esportalo nuovamente in .xlsx."
        )
    if isinstance(errore, InvalidFileException):
        return f"{tipo}: formato del sondaggio non supportato; usa un file Excel .xlsx."
    if isinstance(errore, OSError):
        if isinstance(errore, FileNotFoundError):
            motivo = "file o cartella non trovato"
        elif isinstance(errore, PermissionError):
            motivo = (
                "accesso negato; controlla i permessi e gli eventuali blocchi del file"
            )
        elif isinstance(errore, NotADirectoryError):
            motivo = "il percorso richiede una cartella, ma trova un file"
        elif isinstance(errore, IsADirectoryError):
            motivo = "atteso un file, trovata una cartella"
        else:
            motivo = "operazione sul filesystem non riuscita"
        codici = []
        if errore.errno is not None:
            codici.append(f"errno={errore.errno}")
        if getattr(errore, "winerror", None) is not None:
            codici.append(f"winerror={errore.winerror}")
        dettagli = f" ({', '.join(codici)})" if codici else ""
        return f"{tipo}{dettagli}: {motivo}."
    return f"{tipo}: {errore}"


@contextmanager
def contesto_file(operazione: str):
    try:
        yield
    except (OSError, ParseError, BadZipFile, InvalidFileException) as errore:
        raise ValueError(f"{operazione}: {descrivi_errore(errore)}") from errore
    except ValueError as errore:
        raise ValueError(f"{operazione}: {errore}") from errore
