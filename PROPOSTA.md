Organizzerei il progetto come una piccola applicazione Python locale, versionata con Git, utilizzabile inizialmente da terminale in VS Code e, eventualmente, in seguito con una semplice interfaccia grafica.

La scelta architetturale più importante che farei è **separare completamente il codice e i dati sintetici dai dati reali degli studenti**, utilizzando due ambienti di esecuzione distinti: `dev` e `prod`.

In questo modo potrai sviluppare, eseguire test automatici, utilizzare agenti AI per lavorare sul codice e persino pubblicare il repository su GitHub senza includere dati personali degli studenti.

## **1. Stack tecnologico**

Utilizzerei queste tecnologie:

| Strumento         | Funzione                                           |
| ----------------- | -------------------------------------------------- |
| Python            | Linguaggio di programmazione                       |
| uv                | Gestione dell'ambiente virtuale e delle dipendenze |
| OR-Tools (CP-SAT) | Ottimizzazione della composizione dei gruppi       |
| openpyxl          | Lettura e scrittura dei file Excel                 |
| Typer             | Interfaccia a riga di comando                      |
| pytest            | Test automatici                                    |
| Ruff              | Linting e formattazione del codice                 |
| TOML              | File di configurazione                             |
| Git / GitHub      | Versionamento del codice                           |
| VS Code           | Ambiente di sviluppo                               |

Non utilizzerei inizialmente né un database né pandas: la quantità e la struttura dei dati non giustificano l'introduzione di questi strumenti.

## **2. Organizzazione delle cartelle**

Sul tuo PC Windows organizzerei tre directory separate: il repository di sviluppo, una copia stabile dell'applicazione per l'uso quotidiano e una directory privata con i dati reali.

**C:\Users\forna\\**

**Repos**

**gruppi-laboratorio**

Codice sorgente, test e dati sinteticiRepository di sviluppo

**Apps**

**gruppi-laboratorio**

Versione stabile dell'applicazioneWorktree di produzione

**Dati-scuola**

&#x20;gruppi-laboratorio

&#x20;config.toml

&#x20;elenchi-studenti

&#x20;risultati

I file Excel aggiornati da Microsoft Forms rimarrebbero nelle loro posizioni attuali, presumibilmente nelle cartelle sincronizzate dal OneDrive scolastico. Non sarebbe necessario duplicarli.

### **Struttura del repository**

```
gruppi-laboratorio/
├── .gitignore
├── .python-version
├── pyproject.toml
├── uv.lock
├── README.md
├── AGENTS.md
│
├── src/
│   └── gruppi_laboratorio/
│       ├── __init__.py
│       ├── cli.py
│       ├── config.py
│       ├── models.py
│       ├── roster.py
│       ├── preferences.py
│       ├── matching.py
│       ├── optimizer.py
│       ├── validation.py
│       └── output.py
│
├── scripts/
│   └── generate_synthetic_data.py
│
├── tests/
│   ├── test_roster.py
│   ├── test_preferences.py
│   ├── test_matching.py
│   ├── test_optimizer.py
│   ├── test_integration.py
│   └── fixtures/
│
├── dev/
│   ├── config.toml
│   ├── elenchi-studenti/
│   ├── sondaggi/
│   └── risultati/
│
└── .vscode/
    ├── settings.json
    └── launch.json
```

La cartella `dev` contiene un ambiente di lavoro completo, analogo a quello reale, ma popolato esclusivamente con dati sintetici.

Il repository non conterrebbe neppure i percorsi dei file reali.

## **3. File di configurazione**

Per la tabella di associazione delle classi utilizzerei **TOML**, anziché Excel o JSON.

TOML è facilmente modificabile a mano, consente di inserire commenti e può essere letto dalla libreria standard di Python tramite `tomllib`.

Il file di produzione potrebbe essere strutturato così:

```
[environment]
name = "prod"

[roster]
directory = 'C:\Users\forna\Dati-scuola\gruppi-laboratorio\elenchi-studenti'
filename_pattern = "Elenco_studenti_*.xlsx"
date_regex = '\d{4}-\d{2}-\d{2}'
date_format = "%Y-%m-%d"

class_column = "Classe"
surname_column = "Cognome"
name_column = "Nome"

[preferences]
respondent_column = "Nome"
choices_column = "Indica un massimo di 3 persone che vorresti nel tuo gruppo di laboratorio"
separator = ";"

[output]
directory = "risultati"

[solver]
time_limit_seconds = 60

[classes."2F"]
roster_label = "2F SCIENZE APPLICATE"
survey_file = 'C:\OneDrive - Scuola\Sondaggi\2F.xlsx'

[classes."3A"]
roster_label = "3A SCIENTIFICO"
survey_file = 'C:\OneDrive - Scuola\Sondaggi\3A.xlsx'

[classes."4B"]
roster_label = "4B SCIENTIFICO"
survey_file = 'C:\OneDrive - Scuola\Sondaggi\4B.xlsx'
```

Ho ipotizzato un formato ISO per la data nei nomi dei file e alcuni percorsi esemplificativi, che naturalmente andranno adattati a quelli effettivi.

Il file di sviluppo avrebbe esattamente la stessa struttura, ma utilizzerebbe percorsi relativi verso i dati sintetici.

```
[environment]
name = "dev"

[roster]
directory = "elenchi-studenti"
filename_pattern = "Elenco_studenti_*.xlsx"
date_regex = '\d{4}-\d{2}-\d{2}'
date_format = "%Y-%m-%d"

class_column = "Classe"
surname_column = "Cognome"
name_column = "Nome"

[preferences]
respondent_column = "Nome"
choices_column = "Indica un massimo di 3 persone che vorresti nel tuo gruppo di laboratorio"
separator = ";"

[output]
directory = "risultati"

[solver]
time_limit_seconds = 60

[classes."2F"]
roster_label = "2F SCIENZE APPLICATE"
survey_file = "sondaggi/2F.xlsx"

[classes."3A"]
roster_label = "3A SCIENTIFICO"
survey_file = "sondaggi/3A.xlsx"
```

Tutti i percorsi relativi andrebbero risolti rispetto alla directory contenente il file di configurazione, non rispetto alla directory corrente del terminale.

### **Perché non utilizzare Excel per la configurazione?**

| Formato  | Vantaggi                                      | Svantaggi                              |
| -------- | --------------------------------------------- | -------------------------------------- |
| Excel    | Tabella comoda da modificare                  | Poco adatto alle impostazioni generali |
| JSON     | Standard, semplice da leggere da codice       | Poco leggibile, non consente commenti  |
| YAML     | Molto leggibile                               | Richiede una dipendenza aggiuntiva     |
| **TOML** | Leggibile, commenti, libreria standard Python | Meno comodo per centinaia di classi    |

Per una decina di classi TOML mi sembra la scelta più equilibrata.

## **4. Organizzazione del codice**

Separerei nettamente le operazioni di lettura dei dati, la loro interpretazione e l'ottimizzazione.

**cli.py**

Classe, numero di gruppi, ambiente

**config.py**

Caricamento della configurazione

**roster.py**

Elenco ufficiale più recente

**preferences.py**

Risposte Microsoft Forms

**matching.py**

Associazione delle preferenze agli studenti

**validation.py**

Controllo dei dati e segnalazione delle anomalie

**optimizer.py**

OR-Tools CP-SAT

1\. Vincoli sulle dimensioni

2\. Massimizzazione preferenze reciproche

3\. Massimizzazione preferenze unidirezionali

4\. Sorteggio

**output.py**

Visualizzazione, esportazione e statistiche

In particolare, farei in modo che `optimizer.py` non sappia nulla di Excel, Microsoft Forms, classi scolastiche, nomi o percorsi dei file.

La sua interfaccia potrebbe essere semplicemente:

```
def optimize_groups(    student_ids: list[int],    preferences: set[tuple[int, int]],    num_groups: int,    seed: int | None = None,    time_limit: float = 60,) -> OptimizationResult:    ...
```

Riceverebbe quindi dati del tipo:

```
student_ids = [0, 1, 2, 3, 4, 5]preferences = {    (0, 1),    (1, 0),    (0, 3),    (2, 4),    (4, 2),}
```

Questo renderebbe particolarmente semplice testare l'algoritmo indipendentemente da tutto il resto.

## **5. Lettura e preparazione dei dati**

### **Selezione dell'elenco studenti più recente**

Non utilizzerei la data di ultima modifica del file, ma la data estratta dal suo nome.

Per esempio, avendo questi file:

Elenco_studenti_2026-09-15.xlsx

15 settembre 2026

Elenco_studenti_2026-10-12.xlsx

12 ottobre 2026

Elenco_studenti_2026-12-03.xlsx

3 dicembre 2026

Selezionato

lo script selezionerebbe automaticamente quello del 3 dicembre.

Successivamente filtrerebbe le righe con classe uguale a `roster_label`.

L'elenco ufficiale sarebbe la **fonte di verità per la composizione della classe**. Questo significa che gli studenti che non hanno compilato il sondaggio verrebbero comunque inseriti nei gruppi, mentre eventuali studenti trasferiti non verrebbero inclusi.

### **Associazione dei nominativi**

Dato che nell'elenco ufficiale hai nome e cognome in colonne separate, non è necessario cercare di separare i nomi presenti nelle risposte del form.

Per ogni studente costruirei due chiavi di ricerca:

```
student = Student(    surname="De Luca",    name="Maria Teresa",)
```

| Origine              | Chiave normalizzata    |
| -------------------- | ---------------------- |
| Elenco ufficiale     | `de luca maria teresa` |
| Compilatore del form | `de luca maria teresa` |
| Preferenza espressa  | `maria teresa de luca` |

La normalizzazione dovrebbe gestire maiuscole e minuscole, spazi multipli, apostrofi tipografici e, con cautela, caratteri accentati.

Eviterei invece di utilizzare automaticamente il fuzzy matching: attribuire una preferenza allo studente sbagliato è peggio che segnalare una preferenza non riconosciuta.

In presenza di ambiguità o nominativi non riconosciuti, lo script dovrebbe mostrarti un avviso prima di procedere. Eventuali omonimi esatti richiederebbero un identificativo aggiuntivo.

## **6. Generazione dei dati sintetici**

Non mi limiterei a creare manualmente due o tre file Excel di esempio. Realizzerei uno script apposito per generare interi ambienti di test.

```
uv run python scripts/generate_synthetic_data.py --seed 42
```

Lo script genererebbe:

- più file con gli elenchi degli studenti, relativi a date differenti;
- diverse classi, con numerosità comprese indicativamente tra 15 e 32 studenti;
- file Excel con la stessa struttura di quelli generati da Microsoft Forms;
- studenti con nomi e cognomi composti;
- studenti che non compilano il form;
- studenti che esprimono da zero a tre preferenze;
- risposte duplicate, nominativi non riconosciuti e studenti trasferiti.

Per i nominativi potresti utilizzare la libreria `Faker` con localizzazione `it_IT`, oppure un insieme di nomi e cognomi inventati.

La generazione delle preferenze dovrebbe inoltre simulare situazioni sociali differenti, non soltanto scelte completamente casuali.

**Preferenze casuali**

Scelte indipendenti

**Gruppi di amici**

Comunità ben definite

**Studente molto richiesto**

Preferenze concentrate

**Studenti isolati**

Poche preferenze espresse

Utilizzerei due tipi di dati di test:

| Tipo                                   | Scopo                                                    |
| -------------------------------------- | -------------------------------------------------------- |
| Fixture piccole e deterministiche      | Verificare che il risultato sia matematicamente corretto |
| Dataset sintetici realistici e casuali | Verificare il funzionamento complessivo e le prestazioni |

Per esempio, per verificare la priorità delle preferenze reciproche costruirei deliberatamente una situazione in cui sacrificare una preferenza reciproca consentirebbe di soddisfare tre preferenze unidirezionali. Il test dovrebbe assicurarsi che l'algoritmo non lo faccia.

Per classi molto piccole potresti anche confrontare il risultato di OR-Tools con quello ottenuto enumerando esaustivamente tutte le partizioni possibili.

Il seed del generatore permetterebbe di riprodurre eventuali problemi emersi durante i test.

## **7. Separazione tra sviluppo e produzione con Git worktree**

Considerando che hai già utilizzato Git worktree in altri progetti, adotterei la stessa soluzione anche qui.

Terrei aperto in VS Code soltanto il repository di sviluppo e utilizzerei un worktree separato per l'esecuzione della versione stabile.

Worktree main

Apps/gruppi-laboratorio

Dati reali

Utilizzo quotidiano

Versione verificata

Worktree dev

Repos/gruppi-laboratorio

Dati sintetici

Modifiche al codice

Test e debug

### **Inizializzazione del progetto**

Una volta installato `uv`, eseguirei:

```
cd C:\Users\forna\Repos

uv init --package gruppi-laboratorio
cd gruppi-laboratorio

uv python pin 3.12

uv add ortools openpyxl typer
uv add --dev pytest ruff faker
```

Python 3.12 è una scelta conservativa per questo progetto, non un requisito specifico dell'applicazione.

`uv` gestisce automaticamente l'ambiente virtuale `.venv` e mantiene le versioni delle dipendenze nel file `uv.lock`, che andrebbe incluso nel repository.&#x20;

[image](https://www.google.com/s2/favicons?domain=https://docs.astral.sh\&sz=32)

uv+1



Dopo aver realizzato e committato una prima versione stabile:

```
git branch -M main
git switch -c dev

git worktree add C:\Users\forna\Apps\gruppi-laboratorio main
```

Ogni worktree avrà il proprio ambiente virtuale.

Nella directory di produzione:

```
uv sync --locked --no-dev
```

Quando avrai apportato delle modifiche al codice, potrai eseguire i test in `dev`, committare e, solo quando sei soddisfatto, aggiornare `main`.

Dal worktree di produzione:

```
git merge --ff-only dev
uv sync --locked --no-dev
```

In questo modo non rischierai di trovarti con lo strumento inutilizzabile a scuola perché la sera precedente hai iniziato a modificare l'algoritmo.

## **8. Interfaccia a riga di comando**

Utilizzerei Typer per esporre alcuni semplici comandi, definendo nel `pyproject.toml` un entry point:

```
[project.scripts]
gruppi = "gruppi_laboratorio.cli:app"
```

### **Ambiente di sviluppo**

Il comportamento predefinito dovrebbe essere sempre quello di sviluppo.

```
uv run gruppi genera 2F 6
```

Lo script leggerebbe automaticamente `dev/config.toml` e i relativi dati sintetici.

Prevederei anche questi comandi:

| Comando                        | Funzione                              |
| ------------------------------ | ------------------------------------- |
| `gruppi genera 2F 6`           | Genera 6 gruppi per la 2F             |
| `gruppi classi`                | Elenca le classi configurate          |
| `gruppi verifica 2F`           | Verifica i dati senza generare gruppi |
| `gruppi genera 2F 6 --seed 42` | Genera gruppi con seed specificato    |

### **Ambiente di produzione**

Per utilizzare dati reali richiederei esplicitamente sia l'ambiente di produzione sia il percorso della configurazione privata.

```
uv run --locked --no-dev gruppi genera 2F 6 `
    --env prod `
    --config "C:\Users\forna\Dati-scuola\gruppi-laboratorio\config.toml"
```

Naturalmente non vorrai scrivere questo comando ogni volta.

Realizzerei quindi un piccolo script PowerShell, esterno al repository, che avvia l'applicazione nella directory di produzione e specifica automaticamente il file di configurazione.

Potresti poi utilizzarlo così:

```
.\gruppi.ps1 2F 6
```

Oppure, ancora meglio per l'utilizzo quotidiano, prevederei un'esecuzione interattiva avviabile tramite un collegamento sul desktop.

### **Esempio di utilizzo interattivo**

Windows Terminal

GRUPPI DI LABORATORIO

Ambiente: PRODUZIONE

Elenco studenti: 03/12/2026

Classi disponibili: 2F, 3A, 4B

Seleziona la classe: **2F**

Numero di gruppi: **6**

Studenti iscritti: 26

Studenti che hanno risposto: 24

Dimensioni gruppi: 5, 5, 4, 4, 4, 4

ATTENZIONE: 2 studenti senza risposta.

Procedere? [S/n]: **s**

Soluzione ottimale trovata.

Preferenze reciproche: 11/13

Preferenze unidirezionali: 21/32

Seed: 38471562

[1] Mostra gruppi

[2] Nuovo sorteggio

[3] Esporta risultati

[4] Esci

Esempio di interfaccia con dati fittizi.

Non ritengo necessaria un'interfaccia grafica per la prima versione. Potrai sempre aggiungere tkinter successivamente, senza modificare il resto dell'applicazione.

## **9. Output e archiviazione dei risultati**

Genererei due file per ciascuna esecuzione che decidi di conservare:

```
risultati/
└── 2026-2027/
    └── 2F/
        ├── 2026-12-04_001.txt
        └── 2026-12-04_001.json
```

Il file `.txt` conterrebbe semplicemente i gruppi, in un formato facilmente consultabile durante l'impostazione dell'attività Teams.

**2F — Gruppi di laboratorio**

&#x20;Copia

**Gruppo 1**

Studente A

Studente B

Studente C

Studente D

**Gruppo 2**

Studente E

Studente F

Studente G

Studente H

**Gruppo 3**

Studente I

Studente J

Studente K

Studente L

Il file JSON conterrebbe anche alcuni metadati utili per ricostruire il risultato:

```
{
  "class": "2F",
  "num_students": 26,
  "num_groups": 6,
  "roster_date": "2026-12-03",
  "seed": 38471562,
  "solver_status": "OPTIMAL",
  "mutual_preferences": {
    "total": 13,
    "satisfied": 11
  },
  "one_way_preferences": {
    "total": 32,
    "satisfied": 21
  },
  "groups": []
}
```

Nell'esempio ho omesso i nominativi. Nel file reale sarebbero presenti all'interno di `groups`.

Registrerei anche la versione del codice (hash del commit Git). Non salverei invece una copia di tutte le preferenze espresse, a meno che non emerga una necessità specifica.

Il file JSON avrebbe anche il vantaggio di rendere possibile, in futuro, un'integrazione con Teams o con altri strumenti senza dover modificare l'algoritmo.

## **10. Test automatici**

Organizzerei i test in quattro categorie principali.

| Categoria               | Verifiche                                                                  |
| ----------------------- | -------------------------------------------------------------------------- |
| Importazione            | Selezione del file più recente, filtro della classe, lettura delle colonne |
| Associazione nominativi | Nomi composti, accenti, apostrofi, omonimi, spazi                          |
| Ottimizzazione          | Dimensioni, unicità, priorità, ottimalità                                  |
| Integrazione            | Esecuzione completa a partire dai file Excel sintetici                     |

Alcuni test dell'ottimizzatore sono particolarmente importanti:

```
def test_every_student_is_assigned_once():    ...def test_group_sizes_differ_at_most_by_one():    ...def test_mutual_preferences_have_priority():    ...def test_one_way_preferences_break_ties():    ...def test_students_without_preferences_are_included():    ...def test_randomization_preserves_objectives():    ...def test_matches_brute_force_optimum():    ...
```

Eseguire tutti i test richiederebbe semplicemente:

```
uv run pytest
```

Per il controllo dello stile del codice:

```
uv run ruff check .
uv run ruff format .
```

### **Due dettagli importanti per OR-Tools**

Il primo è che CP-SAT distingue tra una soluzione ammissibile (`FEASIBLE`) e una soluzione di cui è stata dimostrata l'ottimalità (`OPTIMAL`).&#x20;

[image](https://www.google.com/s2/favicons?domain=https://developers.google.com\&sz=32)

Google for Developers



Lo script non dovrebbe confondere i due casi, soprattutto quando esegue le successive fasi di ottimizzazione lessicografica.

Il secondo è la riproducibilità: per i test utilizzerei un seed fisso, ordinamento deterministico degli input e un singolo worker del solutore. Per l'utilizzo reale si potranno utilizzare più worker per accelerare il calcolo, tenendo presente che il solo seed potrebbe non garantire la riproduzione esatta del risultato.

Resta inoltre da decidere se il sorteggio tra soluzioni equivalenti debba essere rigorosamente uniforme o semplicemente casuale. Inizialmente adotterei la seconda interpretazione, molto più semplice da implementare, documentando questa limitazione.

## **11. Protezione dei dati reali durante lo sviluppo con agenti AI**

Questo è un aspetto a cui presterei particolare attenzione, dato che potresti utilizzare Codex o altri agenti di sviluppo per realizzare e mantenere il progetto.

Imposterei più livelli di protezione.

| Protezione              | Implementazione                                                                  |
| ----------------------- | -------------------------------------------------------------------------------- |
| Separazione fisica      | Dati reali fuori dal repository                                                  |
| Ambiente predefinito    | Sempre `dev`                                                                     |
| Accesso alla produzione | Configurazione esplicita obbligatoria                                            |
| Test                    | Utilizzo esclusivo di fixture e dati sintetici                                   |
| Workspace VS Code       | Solo il worktree di sviluppo                                                     |
| Agenti AI               | Istruzioni esplicite nel file `AGENTS.md` e restrizioni di accesso al filesystem |
| Git                     | Esclusione dei risultati e delle configurazioni private                          |

Il `.gitignore` potrebbe contenere:

```
.venv/
__pycache__/
.pytest_cache/
.ruff_cache/

dev/risultati/
dev/elenchi-studenti/
dev/sondaggi/

*.local.toml
config.prod.toml

~$*.xlsx
```

I dataset sintetici generati verrebbero ricreati dallo script, mentre le piccole fixture deterministiche necessarie ai test potrebbero essere committate.

Inserirei inoltre nel file `AGENTS.md` istruzioni di questo tipo:

# Data isolation and development rules

- This application processes personal data belonging to school students.
- All development, debugging, automated testing and performance benchmarking must use synthetic data exclusively.
- Never access, inspect, search, copy, modify or transmit production configuration files, student rosters, survey responses or generated production groups.
- Only use files inside the development repository and its synthetic test environment.
- Do not execute the application in production mode.
- Do not use real student data to generate test fixtures.
- Do not add telemetry or external network requests involving application data.
- Any changes to the optimization algorithm must be accompanied by appropriate automated tests.
- Run the test suite before considering a change complete.

Naturalmente, né `.gitignore` né `AGENTS.md` sono vere barriere di sicurezza: non impediscono tecnicamente a un processo di leggere file esterni al repository. Per una separazione effettiva occorre utilizzare un sandbox che limiti l'accesso al filesystem o, se desideri un isolamento ancora più rigoroso, un account Windows separato con opportune autorizzazioni.

Conserverei inoltre i dati reali in una posizione autorizzata dalla scuola, evitando che vengano sincronizzati involontariamente sul OneDrive personale.

## **12. Ordine in cui svilupperei il progetto**

1. **Inizializzazione del repository**

   Python, uv, struttura del pacchetto, Git, pytest e Ruff.
2. **Generatore di dati sintetici**

   Creazione dei file Excel e delle configurazioni di sviluppo.
3. **Importazione dei dati**

   Lettura elenco, lettura sondaggi, normalizzazione e validazione dei nominativi.
4. **Ottimizzatore OR-Tools**

   Implementazione dei vincoli e delle tre fasi di ottimizzazione, con test di correttezza.
5. **Interfaccia CLI e output**

   Parametri di esecuzione, riepilogo, esportazione, nuovo sorteggio.
6. **Test di integrazione**

   Simulazione dell'intero flusso con dati sintetici.
7. **Predisposizione della produzione**

   Worktree stabile, configurazione privata e collegamento sul desktop.
8. **Eventuali miglioramenti**

   Interfaccia grafica, vincoli manuali, integrazione Teams, ulteriori criteri di ottimizzazione.

In definitiva, utilizzerei un'architettura molto simile a quella di una normale applicazione con ambienti di sviluppo e produzione, ma senza la complessità di server, database, Docker o servizi cloud.

**Un solo codice sorgente, due worktree, due configurazioni, due insiemi di dati completamente separati.**

La caratteristica che considero più importante è che l'intero flusso di lavoro, dall'importazione dei file Excel alla generazione dei gruppi, possa essere sviluppato e verificato senza mai accedere ai dati reali degli studenti. La configurazione di produzione diventerebbe l'ultimo elemento da predisporre, quando tutto il resto è già funzionante e testato.