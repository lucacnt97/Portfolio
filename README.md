# Portfolio Insights PRO 📊

Benvenuto in **Portfolio Insights PRO**, una dashboard avanzata per l'analisi, il monitoraggio e l'ottimizzazione del portafoglio finanziario, sviluppata in Python con Streamlit.

## 🚀 Caratteristiche principali

*   **🏠 Monitoraggio Portafoglio**: Visualizzazione dell'allocazione settoriale, geografica e per emittente. Analisi della serie storica e metriche di rischio (Volatilità, Sharpe Ratio, Max Drawdown).
*   **🎯 Tracking ETF**: Confronto tra asset e benchmark, analisi di correlazione e tracking error.
*   **⚖️ Ottimizzazione (Markowitz + MST)**: Calcolo della Frontiera Efficiente tramite simulazioni Monte Carlo e analisi della struttura del mercato tramite Minimum Spanning Tree (MST).
*   **🔬 Modelli Quantitativi**: Simulazioni predittive avanzate (GARCH + GBM, Bootstrap) con backtesting integrato.
*   **💰 Simulazione PAC**: Simulazione di Piani di Accumulo del Capitale con confronto tra diverse strategie.

## 🛠️ Installazione

Per eseguire la dashboard localmente, segui questi passaggi:

1.  **Clona il repository**:
    ```bash
    git clone https://github.com/tuo-username/Dashboard-Portafoglio.git
    cd Dashboard-Portafoglio
    ```

2.  **Installa le dipendenze**:
    ```bash
    pip install -r requirements.txt
    ```

3.  **Avvia l'applicazione**:
    ```bash
    streamlit run app.py
    ```

## 📂 Struttura del Progetto

*   `app.py`: File principale dell'applicazione Streamlit.
*   `dashboard_portafoglio.py`: Versione interattiva per Jupyter Notebook / IPython.
*   `Database_ETF.xlsx`: Database contenente l'anagrafica degli ETF (Settori, Paesi, Emittenti).
*   `Dati indici/`: Cartella contenente i file CSV con i dati storici degli indici.
*   `requirements.txt`: Elenco delle librerie Python necessarie.

## 📝 Note

I dati vengono scaricati in tempo reale tramite `yfinance`. Assicurati di avere una connessione internet attiva durante l'uso.

---
Sviluppato con ❤️ per l'analisi finanziaria.
