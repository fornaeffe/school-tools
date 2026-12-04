# Sviluppo dei gruppi di laboratorio

## Prima versione da terminale

Comandi, formati degli input e regole di assegnazione sono in [README.md](README.md). Le regole per i dati di sviluppo sono in [AGENTS.md](AGENTS.md). La proposta originale resta in [PROPOSTA.md](PROPOSTA.md).

- `scripts/generate_synthetic_data.py` ricrea il campione a quattro classi, compreso un trasferimento tra i due export dell’elenco.
- `config.py` e `lettori.py` selezionano gli input. `abbinamento.py` risolve i nominativi, segnala le anomalie per riga e classifica le preferenze.
- `ottimizzatore.py` assegna i gruppi, prova i due ottimi in sequenza e sorteggia sulle partizioni a pari punteggio. Il solver riceve gli indici degli studenti e le coppie di preferenza.
- `cli.py` e `output.py` collegano verifica, generazione, riepilogo ed esportazione facoltativa in TXT e JSON. Il programma registra il seed e il nome dell’export usato.

## Verifica del 4 dicembre 2026

- Test automatici su importazione, abbinamento con nomi composti e omonimie, correzioni di risposte, priorità tra i punteggi, confronto esaustivo su un caso piccolo, sorteggio, timeout ed esportazione.
- Prova con i due file sintetici originali della 2F. L’esportazione ha prodotto tre gruppi di dimensioni 3, 2 e 2 per i 7 studenti e le 2 risposte del campione.
- Prova sulle quattro classi sintetiche con 3, 4, 5, 6, 8 e 10 gruppi. In ciascuna delle 24 esecuzioni ogni studente compare una sola volta, le dimensioni differiscono al massimo di uno e i due ottimi sono stati dimostrati.

## Produzione

Il caricamento esplicito di una configurazione esterna e l’esportazione nella cartella configurata sono verificati con un ambiente temporaneo sintetico. Le istruzioni per la prova con il worktree stabile e la configurazione privata sono nel [README](README.md#configurazione-di-produzione). L’avvio interattivo e l’integrazione con Teams restano estensioni della versione da terminale.
