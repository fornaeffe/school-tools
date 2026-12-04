from gruppi_lab.abbinamento import Anomalia, Preferenze, abbina
from gruppi_lab.lettori import Risposta, Studente


def test_abbinamento_composti_accenti_e_segnalazioni():
    studenti = [
        Studente("D'AMICO", "MARIA TERESA"),
        Studente("DE LUCA", "NICOLÒ"),
        Studente("ESEMPIO", "OMONIMA"),
        Studente("ESEMPIO", "OMONIMA"),
        Studente("FITTIZIO", "ASSENTE"),
    ]
    risposte = [
        Risposta(
            "  d’amico   Maria TERESA  ",
            ("Nicolo\u0300 De Luca", "NICOLÒ DE LUCA", "Maria Teresa d’AMICO"),
            2,
        ),
        Risposta(
            "de Luca Nicolò",
            ("Maria Teresa D'Amico", "Omonima Esempio", "Nome Fuoriclasse"),
            4,
        ),
        Risposta("ESEMPIO OMONIMA", ("Nicolò De Luca",), 5),
        Risposta("FUORICLASSE NOME", (), 8),
    ]
    esito = abbina(studenti, risposte)
    assert esito.rispondenti == 2
    assert esito.studenti_ambigui == 2
    assert esito.preferenze == Preferenze(reciproche=((0, 1),))
    assert esito.anomalie == (
        Anomalia(2, "scelta ripetuta"),
        Anomalia(2, "auto-preferenza"),
        Anomalia(4, "scelta ambigua"),
        Anomalia(4, "scelta assente dall’elenco"),
        Anomalia(5, "rispondente ambiguo"),
        Anomalia(8, "rispondente assente dall’elenco"),
    )


def test_ultima_risposta_sostituisce_la_precedente_anche_se_vuota():
    studenti = [Studente("Uno", "Anna"), Studente("Due", "Bruno")]
    risposte = [
        Risposta("Uno Anna", ("Bruno Due",)),
        Risposta("Due Bruno", ("Anna Uno",)),
        Risposta("UNO ANNA", ()),
    ]
    esito = abbina(studenti, risposte)
    assert esito.rispondenti == 2
    assert esito.preferenze == Preferenze(unidirezionali=((1, 0),))
    assert esito.anomalie == (Anomalia(2, "risposta sostituita da una successiva"),)
