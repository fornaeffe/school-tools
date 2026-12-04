from itertools import combinations

import pytest

from gruppi_lab.abbinamento import Preferenze
from gruppi_lab.ottimizzatore import assegna_gruppi


def _punteggi(primo_gruppo, preferenze):
    return tuple(
        sum((a in primo_gruppo) == (b in primo_gruppo) for a, b in archi)
        for archi in (preferenze.reciproche, preferenze.unidirezionali)
    )


def test_reciprocita_precede_piu_scelte_unidirezionali():
    preferenze = Preferenze(((0, 1),), ((0, 2), (0, 3), (2, 3), (1, 4), (1, 5), (4, 5)))
    risultato = assegna_gruppi(6, 2, preferenze, seed=42)
    tutti = [
        _punteggi(gruppo, preferenze)
        for gruppo in combinations(range(6), 3)
        if 0 in gruppo
    ]
    assert (0, 6) in tutti
    assert risultato.fase_incompleta is None
    assert _punteggi(risultato.gruppi[0], preferenze) == max(tutti) == (1, 2)


def test_unidirezionali_decidono_a_parita_di_reciprocita():
    preferenze = Preferenze(((0, 1),), ((0, 2), (1, 2)))
    risultato = assegna_gruppi(6, 2, preferenze, seed=42)
    assert risultato.fase_incompleta is None
    assert _punteggi(risultato.gruppi[0], preferenze) == (1, 2)
    assert risultato.gruppi[0] == (0, 1, 2)


def test_sorteggio_piccolo_ignora_le_permutazioni_dei_gruppi():
    preferenze = Preferenze(((0, 1),))
    risultati = [assegna_gruppi(6, 2, preferenze, seed=seed) for seed in range(10)]
    assert risultati[0] == assegna_gruppi(6, 2, preferenze, seed=0)
    assert len({risultato.gruppi for risultato in risultati}) > 1
    for risultato in risultati:
        assert risultato.sorteggio == "uniforme"
        assert risultato.fase_incompleta is None
        assert _punteggi(risultato.gruppi[0], preferenze) == (1, 0)
        assert 0 in risultato.gruppi[0]
        assert sorted(i for gruppo in risultato.gruppi for i in gruppo) == list(
            range(6)
        )


def test_sorteggio_grande_conserva_entrambi_gli_ottimi():
    preferenze = Preferenze(((0, 1), (2, 3)), ((0, 4), (5, 6), (8, 9)))
    risultato = assegna_gruppi(11, 2, preferenze, seed=42)
    assert risultato.fase_incompleta is None
    assert risultato.sorteggio == "pesi casuali"
    assert _punteggi(risultato.gruppi[0], preferenze) == (2, 3)
    assert sorted(map(len, risultato.gruppi)) == [5, 6]
    assert sorted(i for gruppo in risultato.gruppi for i in gruppo) == list(range(11))


def test_tempo_esaurito_restituisce_una_partizione_provvisoria():
    preferenze = Preferenze(((0, 1),), ((1, 2),))
    risultato = assegna_gruppi(11, 3, preferenze, seed=42, limite=1e-12)
    assert risultato.fase_incompleta == "reciproche"
    assert risultato.sorteggio == "in attesa degli ottimi"
    assert sorted(map(len, risultato.gruppi)) == [3, 4, 4]
    assert sorted(i for gruppo in risultato.gruppi for i in gruppo) == list(range(11))


@pytest.mark.parametrize("gruppi, dimensioni", [(1, [7]), (3, [2, 2, 3]), (7, [1] * 7)])
def test_assegna_anche_senza_preferenze(gruppi, dimensioni):
    risultato = assegna_gruppi(7, gruppi, Preferenze(), seed=42)
    assert risultato.fase_incompleta is None
    assert sorted(map(len, risultato.gruppi)) == dimensioni
    assert sorted(i for gruppo in risultato.gruppi for i in gruppo) == list(range(7))
