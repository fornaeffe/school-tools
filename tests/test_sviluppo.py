import json
import shutil
from pathlib import Path

import pytest
from openpyxl import Workbook
from ortools.sat.python import cp_model
from typer.testing import CliRunner

from gruppi_lab.abbinamento import Preferenze, abbina
from gruppi_lab.cli import app, app_verifica
from gruppi_lab.config import carica_config
from gruppi_lab.lettori import (
    Risposta,
    Studente,
    elenco_piu_recente,
    leggi_elenco,
    leggi_sondaggio,
)

_CONFIG = Path(__file__).resolve().parents[1] / "dev" / "config.toml"
_MODELLO_PROD = _CONFIG.parents[1] / "config.prod.example.toml"
_DOMANDA = "Indica un massimo di 3 persone che vorresti nel tuo gruppo di laboratorio"


@pytest.fixture
def progetto(tmp_path, monkeypatch):
    dev = tmp_path / "dev"
    dev.mkdir()
    (dev / "config.toml").write_bytes(_CONFIG.read_bytes())
    monkeypatch.chdir(tmp_path)
    fonti = carica_config("2F")
    elenco = fonti.elenco
    elenco.mkdir(parents=True)
    fonti.sondaggio.parent.mkdir(parents=True)

    righe = [
        ("classe_desc", "cognome", "nome"),
        ("2F SCIENZE APPLICATE", "ESEMPIO", "ANNA"),
        ("2F SCIENZE APPLICATE", "FITTIZIO", "BRUNO"),
        ("2F SCIENZE APPLICATE", "MODELLO", "CARLA"),
        ("3F SCIENZE APPLICATE", "PROVA", "DARIO"),
    ]
    xml = "".join(
        "<Row>"
        + "".join(f"<Cell><Data>{valore}</Data></Cell>" for valore in riga)
        + "</Row>"
        for riga in righe
    )
    (elenco / "export_01012027-0800.xls").write_text(
        '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"'
        ' xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">'
        f'<Worksheet ss:Name="Table1"><Table>{xml}</Table></Worksheet></Workbook>',
        encoding="utf-8",
    )
    for nome in ("export_31122026-1800.xls", "export_01012027-0759.xls"):
        (elenco / nome).touch()

    libro = Workbook()
    foglio = libro.active
    foglio.title = "Foglio1"
    foglio.append(
        [
            "Id",
            "Ora di inizio",
            "Ora di completamento",
            "Posta elettronica",
            "Nome",
            _DOMANDA,
        ]
    )
    foglio.append(
        [1, None, None, None, "ESEMPIO ANNA", "Bruno Fittizio; Carla Modello;"]
    )
    foglio.append([2, None, None, None, "FITTIZIO BRUNO", None])
    libro.save(fonti.sondaggio)
    libro.close()
    return dev


def test_lettori_sintetici(progetto):
    fonti = carica_config("2F")
    elenco = elenco_piu_recente(fonti.elenco)
    assert elenco.name == "export_01012027-0800.xls"
    assert [studente.nome for studente in leggi_elenco(elenco, fonti)] == [
        "ANNA",
        "BRUNO",
        "CARLA",
    ]
    assert leggi_sondaggio(fonti) == [
        Risposta("ESEMPIO ANNA", ("Bruno Fittizio", "Carla Modello")),
        Risposta("FITTIZIO BRUNO", ()),
    ]


def test_verifica_gruppi(progetto):
    risultato = CliRunner().invoke(app_verifica, ["2f", "2"])
    assert risultato.exit_code == 0
    assert "Studenti: 3 | Risposte: 2" in risultato.output
    assert "Dimensioni previste: 2, 1" in risultato.output


@pytest.mark.parametrize("ambiente", ["dev", "prod"])
@pytest.mark.parametrize("con_predefinito", [False, True])
def test_colonna_preferenze_per_classe(request, ambiente, con_predefinito):
    if ambiente == "prod":
        _, config = request.getfixturevalue("ambiente_prod")
        opzioni = {"ambiente": "prod", "file_config": config}
    else:
        config = request.getfixturevalue("progetto") / "config.toml"
        opzioni = {}
    testo = config.read_text(encoding="utf-8")
    if not con_predefinito:
        testo = testo.replace(f'colonna_preferenze = "{_DOMANDA}"\n', "")
    testo = testo.replace(
        '[classi."2F"]',
        '[classi."2F"]\ncolonna_preferenze = "Con chi vorresti lavorare?"',
    )
    config.write_text(testo, encoding="utf-8")
    fonti = carica_config("2F", **opzioni)
    assert fonti.colonna_preferenze == "Con chi vorresti lavorare?"
    if ambiente == "dev" and con_predefinito:
        assert carica_config("3A").colonna_preferenze == _DOMANDA

    libro = Workbook()
    foglio = libro.active
    foglio.title = fonti.foglio_sondaggio
    foglio.append([fonti.colonna_rispondente, fonti.colonna_preferenze])
    scelte = tuple(f"Nome{i} Sintetico" for i in range(1, 6))
    foglio.append(["Sintetico Nome0", "; ".join(scelte) + ";"])
    libro.save(fonti.sondaggio)
    libro.close()
    risposte = leggi_sondaggio(fonti)
    assert risposte == [Risposta("Sintetico Nome0", scelte)]
    studenti = [Studente("Sintetico", f"Nome{i}") for i in range(6)]
    esito = abbina(studenti, risposte)
    assert esito.preferenze == Preferenze(
        unidirezionali=tuple((0, i) for i in range(1, 6))
    )
    assert esito.anomalie == ()


def test_rifiuta_preferenze_senza_rispondente(progetto):
    fonti = carica_config("2F")
    libro = Workbook()
    foglio = libro.active
    foglio.title = fonti.foglio_sondaggio
    foglio.append([fonti.colonna_rispondente, fonti.colonna_preferenze])
    foglio.append([None, "Nome Sintetico"])
    libro.save(fonti.sondaggio)
    libro.close()
    with pytest.raises(ValueError, match="Risposta non valida alla riga 2"):
        leggi_sondaggio(fonti)


def test_rifiuta_troppi_gruppi(progetto):
    risultato = CliRunner().invoke(app, ["genera", "2F", "4"])
    assert risultato.exit_code != 0
    assert "supera il numero di studenti" in risultato.output


def test_rifiuta_uscita_da_dev(progetto):
    config = progetto / "config.toml"
    testo = config.read_text(encoding="utf-8")
    config.write_text(
        testo.replace(
            'cartella = "elenchi-studenti/simulazione"', 'cartella = "../altro"'
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="dev/elenchi-studenti"):
        carica_config("2F")


def test_cp_sat_disponibile():
    modello = cp_model.CpModel()
    scelta = modello.new_bool_var("scelta")
    modello.maximize(scelta)
    solver = cp_model.CpSolver()
    assert solver.solve(modello) == cp_model.OPTIMAL
    assert solver.value(scelta) == 1


def test_genera_gruppi_e_salva(progetto):
    risultato = CliRunner().invoke(
        app, ["genera", "2F", "2", "--seed", "42", "--salva"]
    )
    assert risultato.exit_code == 0
    assert "Senza risposta abbinata: 1" in risultato.stderr
    assert "Entrambi gli ottimi dimostrati" in risultato.stderr
    assert "ANNA" not in risultato.stderr
    assert "Dimensioni" not in risultato.stdout
    assert risultato.stdout.count("Gruppo ") == 2
    for nome in ("ESEMPIO ANNA", "FITTIZIO BRUNO", "MODELLO CARLA"):
        assert risultato.stdout.count(nome) == 1
    (cartella,) = (progetto / "risultati").iterdir()
    assert (cartella / "gruppi.txt").read_text(encoding="utf-8") == risultato.stdout
    riepilogo = json.loads((cartella / "riepilogo.json").read_text(encoding="utf-8"))
    assert riepilogo["seed"] == 42
    assert riepilogo["fase_incompleta"] is None
    assert riepilogo["unidirezionali"] == {"soddisfatte": 1, "totali": 2}
    assert sorted(map(len, riepilogo["gruppi"])) == [1, 2]


def test_verifica_senza_numero_gruppi(progetto):
    risultato = CliRunner().invoke(app, ["verifica", "2F"])
    assert risultato.exit_code == 0
    assert "Preferenze unidirezionali: 2" in risultato.stdout
    assert "Dimensioni previste" not in risultato.stdout


@pytest.fixture
def ambiente_prod(progetto, monkeypatch):
    fonti = carica_config("2F")
    temporanea = progetto.parent
    worktree = temporanea / "worktree"
    worktree.mkdir()
    privato = temporanea / "cartella privata sintetica"
    privato.mkdir()
    shutil.copytree(fonti.elenco, privato / "elenchi-studenti")
    sondaggi = privato / "sondaggi"
    sondaggi.mkdir()
    shutil.copyfile(fonti.sondaggio, sondaggi / "2F.xlsx")
    config = privato / "config.prod.toml"
    config.write_text(
        _MODELLO_PROD.read_text(encoding="utf-8")
        .replace("ETICHETTA ESATTA NEL FOGLIO ELENCO", fonti.etichetta_elenco)
        .replace('foglio = "Sheet1"', f'foglio = "{fonti.foglio_sondaggio}"'),
        encoding="utf-8",
    )
    monkeypatch.chdir(worktree)
    return worktree, config


@pytest.mark.parametrize("sondaggio_assoluto", [False, True])
def test_flusso_prod_con_input_sintetici(ambiente_prod, sondaggio_assoluto):
    worktree, config = ambiente_prod
    prefisso = ["--env", "prod", "--config", str(config)]
    if sondaggio_assoluto:
        sondaggio = config.parent / "sondaggi" / "2F.xlsx"
        config.write_text(
            config.read_text(encoding="utf-8").replace(
                'sondaggio = "sondaggi/2F.xlsx"', f"sondaggio = '{sondaggio}'"
            ),
            encoding="utf-8",
        )
    runner = CliRunner()
    classi = runner.invoke(app, ["classi", *prefisso])
    assert classi.exit_code == 0
    assert classi.stdout.strip() == "2F"
    verifica = runner.invoke(app, ["verifica", "2F", "2", *prefisso])
    assert verifica.exit_code == 0, verifica.stderr
    assert "Ambiente: produzione" in verifica.stdout
    assert "Studenti: 3 | Risposte: 2" in verifica.stdout
    assert not (config.parent / "risultati").exists()
    generazione = runner.invoke(
        app, ["genera", "2F", "2", "--seed", "42", "--salva", *prefisso]
    )
    assert generazione.exit_code == 0
    assert "Entrambi gli ottimi dimostrati" in generazione.stderr
    assert "ANNA" not in generazione.stderr
    assert str(config.parent) not in generazione.stderr
    (cartella,) = (config.parent / "risultati").iterdir()
    assert (cartella / "gruppi.txt").read_text(encoding="utf-8") == generazione.stdout
    assert (cartella / "riepilogo.json").is_file()
    assert list(worktree.iterdir()) == []


def test_config_privata_richiede_due_opzioni(ambiente_prod):
    _, config = ambiente_prod
    runner = CliRunner()
    senza_ambiente = runner.invoke(app, ["classi", "--config", str(config)])
    assert senza_ambiente.exit_code == 1
    assert "specifica anche --env prod" in senza_ambiente.stderr
    senza_config = runner.invoke(app, ["classi", "--env", "prod"])
    assert senza_config.exit_code == 1
    assert "indica la configurazione privata con --config" in senza_config.stderr


def test_prod_rifiuta_config_nel_worktree(ambiente_prod):
    worktree, _ = ambiente_prod
    risultato = CliRunner().invoke(
        app, ["classi", "--env", "prod", "--config", str(worktree / "config.toml")]
    )
    assert risultato.exit_code == 1
    assert "esterni al worktree" in risultato.stderr


def test_prod_rifiuta_risultati_nel_worktree(ambiente_prod):
    worktree, config = ambiente_prod
    config.write_text(
        config.read_text(encoding="utf-8").replace(
            'cartella = "risultati"', 'cartella = "../worktree/risultati"'
        ),
        encoding="utf-8",
    )
    risultato = CliRunner().invoke(
        app, ["genera", "2F", "2", "--salva", "--env", "prod", "--config", str(config)]
    )
    assert risultato.exit_code == 1
    assert "esterni al worktree" in risultato.stderr
    assert list(worktree.iterdir()) == []


@pytest.mark.parametrize(
    ("caso", "frammenti"),
    [
        ("config_assente", ("configurazione TOML", "FileNotFoundError", "errno=")),
        (
            "cartella_assente",
            ("Ricerca dell’elenco", "[elenco].cartella", "FileNotFoundError"),
        ),
        ("cartella_file", ("Ricerca dell’elenco", "NotADirectoryError")),
        ("nessun_export", ("Ricerca dell’elenco", "export_GGMMAAAA-HHMM.xls")),
        (
            "elenco_xml",
            ("Lettura dell’elenco", "ParseError", "riga 2", "colonna", "SpreadsheetML"),
        ),
        ("sondaggio_assente", ("[classi.2F].sondaggio", "FileNotFoundError")),
        ("sondaggio_zip", ("[classi.2F].sondaggio", "BadZipFile", ".xlsx")),
        (
            "sondaggio_formato",
            ("[classi.2F].sondaggio", "InvalidFileException", ".xlsx"),
        ),
    ],
)
def test_diagnostica_lettura(progetto, caso, frammenti):
    fonti = carica_config("2F")
    if caso == "config_assente":
        (progetto / "config.toml").unlink()
    elif caso in {"cartella_assente", "cartella_file", "nessun_export"}:
        for file in fonti.elenco.iterdir():
            file.unlink()
        if caso != "nessun_export":
            fonti.elenco.rmdir()
        if caso == "cartella_file":
            fonti.elenco.write_text("sintetico", encoding="utf-8")
    elif caso == "elenco_xml":
        elenco_piu_recente(fonti.elenco).write_text(
            "<Workbook>\n</Diverso>", encoding="utf-8"
        )
    elif caso == "sondaggio_assente":
        fonti.sondaggio.unlink()
    elif caso == "sondaggio_zip":
        fonti.sondaggio.write_text("contenuto sintetico riservato", encoding="utf-8")
    elif caso == "sondaggio_formato":
        config = progetto / "config.toml"
        config.write_text(
            config.read_text(encoding="utf-8").replace("2F.xlsx", "2F.xls"),
            encoding="utf-8",
        )
    risultato = CliRunner().invoke(app, ["verifica", "2F"])
    assert risultato.exit_code == 1
    for frammento in frammenti:
        assert frammento in risultato.stderr
    assert risultato.stdout == ""
    assert "Traceback" not in risultato.stderr
    assert str(progetto.parent) not in risultato.stderr
    assert "contenuto sintetico riservato" not in risultato.stderr


@pytest.mark.parametrize("comando", [["verifica", "2F"], ["genera", "2F", "2"]])
def test_diagnostica_accesso_negato(progetto, monkeypatch, comando):
    from gruppi_lab import cli

    def accesso_negato(fonti):
        raise PermissionError(13, "dettaglio privato", "percorso privato")

    monkeypatch.setattr(cli, "leggi_sondaggio", accesso_negato)
    risultato = CliRunner().invoke(app, comando)
    assert risultato.exit_code == 1
    assert "[classi.2F].sondaggio" in risultato.stderr
    assert "PermissionError (errno=13)" in risultato.stderr
    assert "accesso negato" in risultato.stderr
    assert "privato" not in risultato.stderr
    assert risultato.stdout == ""


def test_diagnostica_scrittura(progetto, monkeypatch):
    from gruppi_lab import cli

    def scrittura_negata(*args):
        raise PermissionError(13, "dettaglio privato", "percorso privato")

    monkeypatch.setattr(cli, "salva_risultati", scrittura_negata)
    risultato = CliRunner().invoke(app, ["genera", "2F", "2", "--salva"])
    assert risultato.exit_code == 1
    assert "[risultati].cartella" in risultato.stderr
    assert "PermissionError (errno=13)" in risultato.stderr
    assert "privato" not in risultato.stderr
