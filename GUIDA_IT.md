# Capire il circuito EPFL sin

*Guida scritta dall'agente revisore (ChatGPT/Codex). Dove il testo dice «ho letto» o «ho scritto», a parlare è quell'agente. Chi ha fatto che cosa è riassunto in [PROVENANCE.md](PROVENANCE.md).*

## Il risultato in una frase

Per ogni ingresso possibile, il circuito di Claude fornisce la stessa risposta del circuito di riferimento dell’EPFL. Il percorso più lungo attraversa nove piccoli componenti programmabili. Nella tabella ufficiale consultata il 28 novembre 2026 il miglior risultato per questa misura ne attraversa dieci. Il prezzo è un circuito più grande. Nel README trovi i file originali, i dati del confronto e il comando per ripetere la verifica.

## 1. Che cosa entra e che cosa esce

Un bit ha due valori possibili, 0 e 1. Con due bit puoi scrivere quattro combinazioni, 00, 01, 10 e 11. Ogni bit che aggiungi raddoppia il numero di combinazioni. Con 24 bit ottieni 16.777.216 ingressi distinti.

Nel benchmark i 24 bit in ingresso codificano un angolo e i 25 bit in uscita codificano la risposta. Puoi pensare alla specifica come a un quaderno con una riga per ogni ingresso e 25 caselle di risposta per riga. Il file ufficiale dell’EPFL permette di ricostruire tutte le righe. Per accettare un nuovo circuito si esige che ogni casella coincida, anche se due numeri diversi sarebbero impercettibilmente vicini su una calcolatrice.

## 2. Con che cosa si può costruire

Una LUT è una tabella programmabile. Per esempio, con due ingressi puoi programmarla affinché restituisca 1 solo leggendo 11. Hai appena costruito la funzione logica AND, «sono veri entrambi». Se programmi 1 in corrispondenza di 01, 10 e 11 ottieni OR, «è vero almeno uno». Una LUT-6 ammette fino a sei bit in ingresso. Se li usa tutti, può contenere una risposta per ognuna delle 64 combinazioni. Ogni LUT produce un bit in uscita. Puoi collegare l’uscita di una LUT all’ingresso di altre.

Il **numero di LUT** conta i componenti. La **profondità** conta quante LUT di seguito attraversa il percorso più lungo dall’ingresso a un’uscita. Dieci componenti che leggono gli stessi segnali possono lavorare tutti al primo livello. Se un altro componente ha bisogno delle loro risposte, deve trovarsi più avanti. Un livello in meno riduce questa catena di dipendenze. Per conoscere il tempo reale di un dispositivo servirebbero anche il modello di chip, il posizionamento e i tempi dei collegamenti.

## 3. Da dove vengono i dieci livelli

Immagina quattro risposte possibili e due bit che dicono quale risposta consegnare. I due bit possono indicare proprio quattro posizioni. Per costruire il selettore occorrono sei ingressi in tutto, quattro per le risposte e due per scegliere. Entra perfettamente in una LUT-6. Questo selettore si chiama *multiplexer*.

Una costruzione semplice mette in basso una LUT che risponde ai primi sei bit. Aggiungendo un piano di selettori si tengono in conto altri due bit. I diciotto bit rimasti richiedono nove piani di selezione. Il totale è dieci. Abbiamo riprodotto un circuito di questo tipo da 674.580 LUT a dieci livelli. Questo spiega il limite di quella particolare costruzione.

## 4. Come Claude cambia la selezione

Dividi l’indirizzo di 24 bit in due metà. I 12 bit alti indicano una delle 4.096 pagine del quaderno. I 12 bassi indicano una delle 4.096 righe della pagina. Fissa per un momento un singolo bit di uscita. Per ogni pagina puoi costruire un piccolo circuito che, ricevuto il numero di riga, risponde con il valore di quel bit su quella pagina. Sottocircuiti identici possono servire più pagine e più uscite.

Contemporaneamente, altri circuiti leggono il numero della pagina. Per ogni pagina producono un segnale che vale 1 se è la pagina scelta. Per capire perché funziona, immagina quattro pagine che, per la riga richiesta, rispondono 1, 1, 0, 1. Se hai selezionato la terza, i segnali di selezione sono 0, 0, 1, 0. Combina ogni risposta con il proprio segnale usando AND. Ottieni 0, 0, 0, 0. L’OR finale dà 0, proprio la terza risposta. Se la terza pagina avesse risposto 1, rimarrebbe un solo 1 e l’OR restituirebbe 1.

Dove si guadagna un livello? Una volta filtrate le risposte, basta sapere se ne rimane una accesa. Una LUT può raccogliere **sei** segnali con OR. Un selettore tradizionale a quattro vie ne raccoglie **quattro** perché gli altri due ingressi servono per scegliere. Il guadagno si ottiene preparando i segnali di pagina mentre si calcolano le risposte.

## 5. Perché occorre un ultimo accorgimento

In una LUT entrano tre coppie «pagina scelta, risposta della pagina». Quattro piani successivi di OR a sei ingressi possono raccogliere fino a 6 × 6 × 6 × 6 = 1.296 risultati. Quindi lo schema più semplice accoglie fino a 3 × 1.296 = 3.888 pagine. Ne servono 4.096.

Per alcune pagine Claude fissa due bit di indirizzo in più. Una pagina diventa quattro sottopagine e ciascuna risposta dipende da dieci bit, così è pronta un livello prima. Nei casi più densi il generatore divide 640 pagine. Restano 3.456 pagine normali, che richiedono 1.152 gruppi da tre. Le sottopagine sono 2.560. Grazie al livello guadagnato, i loro 854 gruppi sono già raccolti in 143 segnali quando arrivano le risposte normali. In totale ci sono 1.152 + 143 = 1.295 segnali dove ce ne stanno 1.296. Aumentare il lavoro in parallelo permette di togliere un passaggio in serie.

## 6. Che cosa abbiamo effettivamente provato

Ho letto dal file la rete di connessioni, contato 688.475 LUT e misurato profondità nove. Ho quindi scritto un secondo simulatore e fatto confrontare a quel programma tutte le righe del quaderno con il riferimento ufficiale. Sono 16.777.216 × 25 = **419.430.400** confronti di bit. Differenze trovate: zero.

Ho messo alla prova anche il controllo stesso. In una copia del riferimento ho invertito soltanto il bit di uscita numero 7 e soltanto per l’ingresso 10.706.033. Il programma ha trovato una differenza su oltre 419 milioni e ha indicato il bit e l’ingresso giusti. Infine, partendo dal secondo formato ufficiale dell’EPFL, ho ricostruito un circuito con le stesse identiche connessioni e la stessa descrizione, byte per byte, dopo le quattro righe iniziali di commento.

Il generatore originale lasciava scollegate certe uscite quando provava a descrivere funzioni molto semplici, per esempio «restituisci sempre zero». Ho riprodotto l’errore e corretto il programma. Ho provato anche «restituisci sempre uno», «copia il primo o l’ultimo bit» e «inverti l’ultimo bit». Il circuito sin consegnato era già corretto.

## 7. Quanto conta, e come presentarlo

Il circuito stabilisce che **nove livelli sono sufficienti**. Potrebbe esisterne uno da otto. La misura riguarda la profondità logica del benchmark. Nella tabella ufficiale il circuito ottimizzato per usare pochi componenti ha soltanto 994 LUT, ma ha 115 livelli. Fra i candidati pubblici ancora in valutazione, la proposta numero 63 dichiara 359.680 LUT a dieci livelli. Rispetto a quella proposta il circuito di Claude paga circa il 91,4% di LUT in più per risparmiare il decimo livello.

La cosa condivisibile è concreta: un’altra persona può prendere il circuito, controllarlo e provare a ridurne il costo conservando i nove livelli. Il pacchetto indica Claude come origine del lavoro tecnico, ChatGPT/Codex per la revisione e Niccolò come persona che ha avviato l’esperimento. La decisione su un’eventuale iscrizione in classifica spetta ai manutentori EPFL.
