# Gruppi di laboratorio

Esegui i comandi dalla radice del progetto con uv e Python 3.12.

```powershell
uv sync --locked
uv run python scripts/generate_synthetic_data.py --seed 42
uv run gruppi classi
uv run gruppi verifica 2F 6
uv run gruppi genera 2F 6 --seed 42 --salva
```

`genera` stampa le liste da copiare in Teams. Il riepilogo indica dimensioni, punteggi e righe del sondaggio da controllare. `--salva` archivia `gruppi.txt` e `riepilogo.json` in una cartella per esecuzione sotto `dev/risultati/`. Il comando `uv run verifica-gruppi 2F 6` rimane disponibile.

## Dati sintetici

Il generatore ricrea due elenchi datati e quattro sondaggi nelle sottocartelle `simulazione` di `dev/elenchi-studenti/` e `dev/sondaggi/`. Le classi `2F`, `3A`, `4B` e `5C` hanno rispettivamente 26, 28, 25 e 30 studenti. I sondaggi riproducono gruppi di amici, scelte trasversali, uno studente molto richiesto, mancate risposte e anomalie. I due file del campione originale restano nelle cartelle superiori.

`dev/config.toml` associa ogni classe alla sua etichetta nell’elenco e al suo sondaggio. Viene scelto l’export più recente dalla data nel nome `export_GGMMAAAA-HHMM.xls`. L’elenco è in formato SpreadsheetML e il sondaggio `.xlsx` segue le intestazioni di Microsoft Forms. Usa soltanto dati sintetici per sviluppo e verifica, come indicato in [AGENTS.md](AGENTS.md).

Gli errori di lettura indicano l’operazione fallita e la sezione del config da controllare. Gli errori di accesso riportano il tipo e i codici di sistema disponibili (`errno`, `winerror`); gli errori XML riportano riga e colonna. Un elenco `.xls` deve contenere XML SpreadsheetML, mentre il sondaggio deve essere un vero `.xlsx`: poterli aprire in Excel non garantisce il formato richiesto. I messaggi di accesso e formato non includono percorsi privati o contenuti delle celle.

## Configurazione di produzione

Dal worktree di produzione, copia [config.prod.example.toml](config.prod.example.toml) in una cartella privata esterna a entrambi i worktree. Adatta `[elenco].cartella` e, per ogni classe, l’etichetta esatta dell’elenco e il percorso locale del sondaggio. Imposta `[risultati].cartella` per scegliere dove `--salva` archivia i file. I percorsi relativi partono dalla cartella del TOML privato. Per i percorsi assoluti di Windows usa gli apici singoli nel TOML. I formati e i nomi degli export sono quelli descritti sopra.

Imposta `$configGruppi` al percorso del tuo file privato e poi elenca le classi, controlla il sondaggio e genera i gruppi.

```powershell
$configGruppi = 'C:\PercorsoPrivato\config.prod.toml'
uv run --locked --no-dev gruppi classi --env prod --config $configGruppi
uv run --locked --no-dev gruppi verifica 2F 6 --env prod --config $configGruppi
uv run --locked --no-dev gruppi genera 2F 6 --env prod --config $configGruppi --salva
```

L’ambiente predefinito è `dev`. Per accedere alla configurazione privata servono entrambe le opzioni `--env prod` e `--config`. Se ometti `[risultati]`, `--salva` usa una sottocartella `risultati` accanto al TOML. Con `--salva` conservi copie contenenti i nominativi, quindi scegli una cartella privata.

Per usare un’intestazione diversa per una classe, aggiungi `colonna_preferenze` nella sua sezione:

```toml
[classi."2F"]
etichetta_elenco = "ETICHETTA ESATTA NEL FOGLIO ELENCO"
sondaggio = "sondaggi/2F.xlsx"
colonna_preferenze = "Con chi vorresti lavorare?"
```

Il valore deve coincidere con l’intestazione nel sondaggio. Se manca nella classe, viene usato `[sondaggi].colonna_preferenze`; il valore comune può essere omesso se ogni classe specifica il proprio. La regola vale anche in `dev/config.toml`.

## Regole di assegnazione

Le preferenze nella cella del sondaggio sono separate da `;` e non hanno un limite numerico nel programma.

Ogni studente dell’elenco entra in un gruppo, anche in assenza di risposta. Le dimensioni differiscono al massimo di uno. Il confronto dei nominativi normalizza maiuscole, spazi e apostrofi tipografici e conserva gli accenti. Una risposta o scelta con un nome assente o ambiguo viene ignorata e segnalata. Gli omonimi rimangono studenti distinti. Se uno studente ha inviato più risposte, vale l’ultima riga del foglio, anche se vuota. Le auto-preferenze e le ripetizioni nella stessa risposta sono scartate.

CP-SAT massimizza prima le coppie reciproche e poi le preferenze unidirezionali, fissando il primo ottimo. Il sorteggio conserva entrambi i punteggi e conta una sola volta le partizioni equivalenti per numerazione dei gruppi. Fino a otto studenti il sorteggio è uniforme se completa l’enumerazione. Per casi più grandi con preferenze applica pesi casuali alle assegnazioni canoniche e può dare probabilità diverse alle partizioni. Per un nuovo sorteggio usa un altro `--seed` o ometti l’opzione. Tentativi diversi possono restituire la stessa partizione. Lo stesso seed permette di ripetere l’estrazione con gli stessi input e la stessa versione del solver, quando il limite di tempo non interrompe la ricerca.

`--secondi` imposta il limite complessivo della ricerca, pari a 60 secondi per impostazione predefinita. Se manca la prova di un ottimo, la lista è segnalata come provvisoria e il sorteggio resta in attesa. Se si esaurisce soltanto il tempo del sorteggio, il risultato conserva i due ottimi già provati.

## Verifica del progetto

```powershell
uv run pytest
uv run ruff check
```
