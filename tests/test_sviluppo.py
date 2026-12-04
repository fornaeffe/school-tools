import json
from pathlib import Path

import pytest
from openpyxl import Workbook
from ortools.sat.python import cp_model
from typer.testing import CliRunner

from gruppi_lab.cli import app, app_verifica
from gruppi_lab.config import carica_config
from gruppi_lab.lettori import (
    Risposta,
    elenco_piu_recente,
    leggi_elenco,
    leggi_sondaggio,
)

_CONFIG = Path(__file__).resolve().parents[1] / "dev" / "config.toml"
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
