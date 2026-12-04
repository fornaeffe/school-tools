# Sviluppo e test

- Usa esclusivamente dati sintetici. Gli input di lavoro sono in `dev/elenchi-studenti/` e `dev/sondaggi/`. Per i test unitari usa anche file sintetici generati in una cartella temporanea.
- Non leggere dati reali, configurazioni private o OneDrive scolastico. Non seguire collegamenti o reindirizzamenti fuori dalle cartelle sintetiche.
- Non aggiungere gli Excel a Git. Anche un file con celle sintetiche può conservare metadati scolastici. Evita nomi, indirizzi e metadati nei log.
- Dalla radice del progetto esegui `uv run pytest` e `uv run ruff check`. Il README descrive il comando di verifica e i requisiti dell’ottimizzatore.
