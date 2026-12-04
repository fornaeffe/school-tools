from contextlib import contextmanager
from typing import Annotated
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import typer
from openpyxl.utils.exceptions import InvalidFileException

from gruppi_lab.abbinamento import abbina
from gruppi_lab.config import carica_config, classi_configurate
from gruppi_lab.lettori import elenco_piu_recente, leggi_elenco, leggi_sondaggio
from gruppi_lab.ottimizzatore import assegna_gruppi, dimensioni_gruppi
from gruppi_lab.output import (
    diagnostica,
    formatta_gruppi,
    nomi_per_gruppo,
    salva_risultati,
)

app = typer.Typer(add_completion=False, no_args_is_help=True)
app_verifica = typer.Typer(add_completion=False)
Classe = Annotated[str, typer.Argument(help="Etichetta breve della classe sintetica.")]
Gruppi = Annotated[int, typer.Argument(min=1, help="Numero di gruppi desiderato.")]


@contextmanager
def _errori_cli():
    try:
        yield
    except (ValueError, RuntimeError) as errore:
        typer.echo(f"Errore: {errore}", err=True)
        raise typer.Exit(1) from errore
    except (KeyError, TypeError) as errore:
        typer.echo("Errore: controlla la struttura di dev/config.toml.", err=True)
        raise typer.Exit(1) from errore
    except (OSError, ParseError, BadZipFile, InvalidFileException) as errore:
        typer.echo(
            "Errore: controlla che gli input sintetici esistano e siano leggibili.",
            err=True,
        )
        raise typer.Exit(1) from errore


def _prepara(classe: str, quanti_gruppi: int | None, *, err: bool = False):
    fonti = carica_config(classe)
    elenco = elenco_piu_recente(fonti.elenco)
    studenti = leggi_elenco(elenco, fonti)
    dimensioni = dimensioni_gruppi(
        len(studenti), 1 if quanti_gruppi is None else quanti_gruppi
    )
    risposte = leggi_sondaggio(fonti)
    abbinamento = abbina(studenti, risposte)
    typer.echo(
        f"{classe} | {elenco.name} | Studenti: {len(studenti)} | Risposte: {len(risposte)}",
        err=err,
    )
    if quanti_gruppi is not None:
        typer.echo("Dimensioni previste: " + ", ".join(map(str, dimensioni)), err=err)
    for riga in diagnostica(abbinamento, len(studenti)):
        typer.echo(riga, err=err)
    return elenco, studenti, abbinamento


@app.command()
def classi() -> None:
    """Elenca le classi configurate."""
    with _errori_cli():
        for classe in classi_configurate():
            typer.echo(classe)


@app.command()
def verifica(
    classe: Annotated[
        str, typer.Argument(help="Etichetta breve della classe sintetica.")
    ],
    gruppi: Annotated[
        int | None, typer.Argument(min=1, help="Numero di gruppi desiderato.")
    ] = None,
) -> None:
    """Verifica gli input sintetici e mostra le anomalie del sondaggio."""
    with _errori_cli():
        _, _, abbinamento = _prepara(classe.strip().upper(), gruppi)
        typer.echo(f"Coppie reciproche: {len(abbinamento.preferenze.reciproche)}")
        typer.echo(
            f"Preferenze unidirezionali: {len(abbinamento.preferenze.unidirezionali)}"
        )


@app_verifica.command()
def verifica_compatibile(classe: Classe, gruppi: Gruppi) -> None:
    """Verifica gli input sintetici e calcola le dimensioni dei gruppi."""
    verifica(classe, gruppi)


@app.command()
def genera(
    classe: Classe,
    gruppi: Gruppi,
    seed: Annotated[
        int | None, typer.Option(help="Ripete il sorteggio con lo stesso seed.")
    ] = None,
    secondi: Annotated[
        float, typer.Option(help="Limite di tempo del solver in secondi.")
    ] = 60,
    salva: Annotated[
        bool, typer.Option(help="Salva i gruppi e il riepilogo in dev/risultati/.")
    ] = False,
) -> None:
    """Genera liste da copiare in Teams."""
    classe = classe.strip().upper()
    with _errori_cli():
        elenco, studenti, abbinamento = _prepara(classe, gruppi, err=True)
        preferenze = abbinamento.preferenze
        assegnazione = assegna_gruppi(
            len(studenti), gruppi, preferenze, seed=seed, limite=secondi
        )
        if assegnazione.fase_incompleta:
            typer.echo(
                f"Assegnazione provvisoria. Ottimo da dimostrare per la fase {assegnazione.fase_incompleta}.",
                err=True,
            )
        else:
            typer.echo("Entrambi gli ottimi dimostrati.", err=True)
        typer.echo(
            f"Coppie reciproche soddisfatte: {assegnazione.reciproche}/{len(preferenze.reciproche)}",
            err=True,
        )
        typer.echo(
            f"Preferenze unidirezionali soddisfatte: {assegnazione.unidirezionali}/{len(preferenze.unidirezionali)}",
            err=True,
        )
        typer.echo(
            f"Seed: {assegnazione.seed} | Sorteggio: {assegnazione.sorteggio}", err=True
        )
        membri = nomi_per_gruppo(studenti, assegnazione)
        testo = formatta_gruppi(classe, membri)
        typer.echo(testo, nl=False)
        if salva:
            try:
                cartella = salva_risultati(
                    classe, elenco, membri, testo, assegnazione, abbinamento
                )
            except OSError as errore:
                typer.echo(
                    "Errore: impossibile salvare i risultati in dev/risultati/.",
                    err=True,
                )
                raise typer.Exit(1) from errore
            typer.echo(f"Risultati salvati in {cartella}", err=True)
