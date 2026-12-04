from dataclasses import dataclass
from math import isfinite
from random import Random
from secrets import randbits
from time import monotonic

from ortools.sat.python import cp_model

from gruppi_lab.abbinamento import Preferenze

type Partizione = tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class Assegnazione:
    gruppi: Partizione
    reciproche: int
    unidirezionali: int
    seed: int
    fase_incompleta: str | None
    sorteggio: str


def dimensioni_gruppi(studenti: int, gruppi: int) -> tuple[int, ...]:
    if not studenti:
        raise ValueError("Nessuno studente trovato per la classe configurata.")
    if gruppi < 1:
        raise ValueError("Serve almeno un gruppo.")
    if gruppi > studenti:
        raise ValueError("Il numero di gruppi supera il numero di studenti.")
    base, resto = divmod(studenti, gruppi)
    return (base + 1,) * resto + (base,) * (gruppi - resto)


def _partizione(etichette: list[int], numero_gruppi: int) -> Partizione:
    gruppi = [[] for _ in range(numero_gruppi)]
    for studente, gruppo in enumerate(etichette):
        gruppi[gruppo].append(studente)
    return tuple(map(tuple, gruppi))


class _Campione(cp_model.CpSolverSolutionCallback):
    def __init__(self, etichette: list[cp_model.IntVar], casuale: Random) -> None:
        super().__init__()
        self.etichette = etichette
        self.casuale = casuale
        self.visitate = 0
        self.estratta = []

    def on_solution_callback(self) -> None:
        self.visitate += 1
        if self.casuale.randrange(self.visitate) == 0:
            self.estratta = [self.value(etichetta) for etichetta in self.etichette]


def assegna_gruppi(
    studenti: int,
    gruppi: int,
    preferenze: Preferenze,
    *,
    seed: int | None = None,
    limite: float = 60,
) -> Assegnazione:
    dimensioni = dimensioni_gruppi(studenti, gruppi)
    if not isfinite(limite) or limite <= 0:
        raise ValueError("Il limite di tempo deve essere un numero finito e positivo.")
    seed = randbits(32) if seed is None else seed
    casuale = Random(seed)
    reciproche = preferenze.reciproche
    unidirezionali = preferenze.unidirezionali
    if gruppi in (1, studenti) or not (reciproche or unidirezionali):
        ordine = list(range(studenti))
        casuale.shuffle(ordine)
        partizione = []
        inizio = 0
        for dimensione in dimensioni:
            fine = inizio + dimensione
            partizione.append(tuple(sorted(ordine[inizio:fine])))
            inizio = fine
        return Assegnazione(
            tuple(sorted(partizione)),
            len(reciproche) if gruppi == 1 else 0,
            len(unidirezionali) if gruppi == 1 else 0,
            seed,
            None,
            "partizione unica" if gruppi in (1, studenti) else "uniforme",
        )

    scadenza = monotonic() + limite
    modello = cp_model.CpModel()
    membri = [
        [modello.new_bool_var(f"m_{i}_{g}") for g in range(gruppi)]
        for i in range(studenti)
    ]
    etichette = []
    massimo = 0
    for i, riga in enumerate(membri):
        modello.add_exactly_one(riga)
        etichetta = modello.new_int_var(0, min(i, gruppi - 1), f"g_{i}")
        modello.add(etichetta == sum(g * membro for g, membro in enumerate(riga)))
        etichette.append(etichetta)
        # La prima apparizione di un gruppo segue quella dei gruppi precedenti.
        if i:
            modello.add(etichetta <= massimo + 1)
            precedente = massimo
            massimo = modello.new_int_var(0, min(i, gruppi - 1), f"max_{i}")
            modello.add_max_equality(massimo, [precedente, etichetta])

    for colonna in zip(*membri, strict=True):
        modello.add_linear_constraint(sum(colonna), dimensioni[-1], dimensioni[0])

    stessa = {}
    for a, b in (*reciproche, *unidirezionali):
        coppia = (a, b) if a < b else (b, a)
        insieme = modello.new_bool_var(f"insieme_{a}_{b}")
        modello.add(etichette[a] == etichette[b]).only_enforce_if(insieme)
        modello.add(etichette[a] != etichette[b]).only_enforce_if(~insieme)
        stessa[coppia] = insieme

    obiettivi = (
        ("reciproche", sum(stessa[a, b] for a, b in reciproche)),
        (
            "unidirezionali",
            sum(stessa[min(a, b), max(a, b)] for a, b in unidirezionali),
        ),
    )
    # Una partizione bilanciata è sempre disponibile come punto di partenza.
    migliore = [g for g, dimensione in enumerate(dimensioni) for _ in range(dimensione)]

    def punteggi(assegnati: list[int]) -> tuple[int, int]:
        return (
            sum(assegnati[a] == assegnati[b] for a, b in reciproche),
            sum(assegnati[a] == assegnati[b] for a, b in unidirezionali),
        )

    def risultato(fase: str | None, sorteggio: str) -> Assegnazione:
        n_reciproche, n_unidirezionali = punteggi(migliore)
        return Assegnazione(
            _partizione(migliore, gruppi),
            n_reciproche,
            n_unidirezionali,
            seed,
            fase,
            sorteggio,
        )

    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    for fase, obiettivo in obiettivi:
        if isinstance(obiettivo, int):
            continue
        rimanente = scadenza - monotonic()
        if rimanente <= 0:
            return risultato(fase, "in attesa degli ottimi")
        modello.clear_hints()
        for etichetta, valore in zip(etichette, migliore, strict=True):
            modello.add_hint(etichetta, valore)
        modello.maximize(obiettivo)
        solver.parameters.max_time_in_seconds = rimanente
        stato = solver.solve(modello)
        if stato in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            candidata = [solver.value(etichetta) for etichetta in etichette]
            if punteggi(candidata) >= punteggi(migliore):
                migliore = candidata
        if stato in (cp_model.FEASIBLE, cp_model.UNKNOWN):
            return risultato(fase, "in attesa degli ottimi")
        if stato != cp_model.OPTIMAL:
            raise RuntimeError("Errore interno nella ricerca dell’assegnazione.")
        modello.add(obiettivo == solver.value(obiettivo))

    rimanente = scadenza - monotonic()
    if rimanente <= 0:
        return risultato(None, "tempo esaurito")
    modello.clear_hints()
    modello.clear_objective()
    solver.parameters.max_time_in_seconds = min(rimanente, 3.0)
    solver.parameters.max_deterministic_time = 0.6
    if studenti <= 8:
        solver.parameters.enumerate_all_solutions = True
        campione = _Campione(etichette, casuale)
        if solver.solve(modello, campione) == cp_model.OPTIMAL:
            migliore = campione.estratta
            return risultato(None, "uniforme")
    else:
        pesi = [casuale.randint(-1000, 1000) for _ in range(studenti * gruppi)]
        variabili = [membro for riga in membri for membro in riga]
        modello.maximize(cp_model.LinearExpr.weighted_sum(variabili, pesi))
        for etichetta, valore in zip(etichette, migliore, strict=True):
            modello.add_hint(etichetta, valore)
        if solver.solve(modello) in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            migliore = [solver.value(etichetta) for etichetta in etichette]
            return risultato(None, "pesi casuali")
    return risultato(None, "tempo esaurito")
