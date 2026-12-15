from contextlib import contextmanager
from pathlib import Path
from typing import Annotated
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

import typer
from openpyxl.utils.exceptions import InvalidFileException

from gruppi_lab.abbinamento import abbina
from gruppi_lab.config import (
    Ambiente,
    carica_config,
    classi_configurate,
    senza_reindirizzamenti,
)
from gruppi_lab.errori import contesto_file, descrivi_errore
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
Classe = Annotated[str, typer.Argument(help="Etichetta breve della classe.")]
Gruppi = Annotated[int, typer.Argument(min=1, help="Numero di gruppi desiderato.")]
OpzioneAmbiente = Annotated[
    Ambiente, typer.Option("--env", help="Ambiente di esecuzione.")
]
OpzioneConfig = Annotated[
    Path | None, typer.Option("--config", help="File TOML privato per --env prod.")
]


@contextmanager
def _errori_cli():
    try:
        yield
    except (ValueError, RuntimeError) as errore:
        typer.echo(f"Errore: {errore}", err=True)
        raise typer.Exit(1) from errore
    except (KeyError, TypeError) as errore:
        typer.echo(
            "Errore: controlla la struttura del file di configurazione TOML.", err=True
        )
        raise typer.Exit(1) from errore
    except (OSError, ParseError, BadZipFile, InvalidFileException) as errore:
        typer.echo(f"Errore: {descrivi_errore(errore)}", err=True)
        raise typer.Exit(1) from errore


def _prepara(
    classe: str,
    quanti_gruppi: int | None,
    ambiente: Ambiente,
    configurazione: Path | None,
    *,
    err: bool = False,
):
    fonti = carica_config(classe, ambiente=ambiente, file_config=configurazione)
    with contesto_file("Ricerca dell’elenco più recente ([elenco].cartella)"):
        elenco = elenco_piu_recente(
            fonti.elenco, file_sincronizzati=ambiente == Ambiente.PROD
        )
    with contesto_file(
        "Lettura dell’elenco selezionato ([elenco]; atteso SpreadsheetML XML, "
        "l’estensione .xls da sola non basta)"
    ):
        studenti = leggi_elenco(elenco, fonti)
    dimensioni = dimensioni_gruppi(
        len(studenti), 1 if quanti_gruppi is None else quanti_gruppi
    )
    with contesto_file(f"Lettura del sondaggio ([classi.{classe}].sondaggio)"):
        risposte = leggi_sondaggio(fonti)
    abbinamento = abbina(studenti, risposte)
    if ambiente == Ambiente.PROD:
        typer.echo("Ambiente: produzione", err=err)
    typer.echo(
        f"{classe} | {elenco.name} | Studenti: {len(studenti)} | Risposte: {len(risposte)}",
        err=err,
    )
    if quanti_gruppi is not None:
        typer.echo("Dimensioni previste: " + ", ".join(map(str, dimensioni)), err=err)
    for riga in diagnostica(abbinamento, len(studenti)):
        typer.echo(riga, err=err)
    return fonti, elenco, studenti, abbinamento


@app.command()
def classi(
    ambiente: OpzioneAmbiente = Ambiente.DEV, config: OpzioneConfig = None
) -> None:
    """Elenca le classi configurate."""
    with _errori_cli():
        for classe in classi_configurate(ambiente=ambiente, file_config=config):
            typer.echo(classe)


@app.command()
def verifica(
    classe: Classe,
    gruppi: Annotated[
        int | None, typer.Argument(min=1, help="Numero di gruppi desiderato.")
    ] = None,
    ambiente: OpzioneAmbiente = Ambiente.DEV,
    config: OpzioneConfig = None,
) -> None:
    """Verifica gli input e mostra le anomalie del sondaggio."""
    with _errori_cli():
        _, _, _, abbinamento = _prepara(
            classe.strip().upper(), gruppi, ambiente, config
        )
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
        bool,
        typer.Option(
            help="Salva i gruppi e il riepilogo nella cartella dei risultati."
        ),
    ] = False,
    ambiente: OpzioneAmbiente = Ambiente.DEV,
    config: OpzioneConfig = None,
) -> None:
    """Genera liste da copiare in Teams."""
    classe = classe.strip().upper()
    with _errori_cli():
        fonti, elenco, studenti, abbinamento = _prepara(
            classe, gruppi, ambiente, config, err=True
        )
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
                if ambiente == Ambiente.DEV and not senza_reindirizzamenti(
                    Path.cwd(), fonti.risultati
                ):
                    raise ValueError("Usa la cartella locale dev/risultati/.")
                cartella = salva_risultati(
                    fonti.risultati,
                    classe,
                    elenco,
                    membri,
                    testo,
                    assegnazione,
                    abbinamento,
                )
            except OSError as errore:
                typer.echo(
                    "Errore: scrittura nella cartella dei risultati "
                    f"([risultati].cartella): {descrivi_errore(errore)}",
                    err=True,
                )
                raise typer.Exit(1) from errore
            if ambiente == Ambiente.DEV:
                typer.echo(
                    f"Risultati salvati in {cartella.relative_to(Path.cwd())}", err=True
                )
            else:
                typer.echo(
                    f"Risultati salvati nella sottocartella {cartella.name} della cartella configurata.",
                    err=True,
                )
