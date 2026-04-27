# INSTALLAZIONE DIPENDENZE (esegui una volta)
!pip install ipywidgets yfinance matplotlib pandas openpyxl -q

import matplotlib.pyplot as plt
import pandas as pd
from collections import defaultdict
import ipywidgets as widgets
from IPython.display import display, clear_output
import io
import os

# =============================================================================
# GESTIONE DATABASE ETF (EXCEL-BASED)
# =============================================================================

class ETFDatabaseManager:
    def __init__(self, filename="Database_ETF.xlsx"):
        self.filename = filename
        self.sectors = {}    # {Ticker: {Settore: Peso}}
        self.geography = {}  # {Ticker: {Paese: Peso}}
        self.issuers = {}    # {Ticker: Emittente}
        self.errors = []
        
    def load_from_excel(self):
        """Carica dati dai 3 fogli dell'Excel: Settori, Paesi, Emittenti"""
        if not os.path.exists(self.filename):
            self.errors.append(f"⚠️ File '{self.filename}' non trovato nella cartella corrente.")
            return False
        
        try:
            self.errors = []
            xlsx = pd.read_excel(self.filename, sheet_name=None)
            
            # --- 1. SETTORI ---
            if 'Settori' in xlsx:
                df = xlsx['Settori']
                for ticker, group in df.groupby('Ticker'):
                    ticker = str(ticker).strip().upper()
                    data = {}
                    for _, row in group.iterrows():
                        val = float(row['Peso'])
                        data[str(row['Settore']).strip()] = val / 100 if val > 1 else val
                    
                    if abs(sum(data.values()) - 1.0) > 0.01:
                        self.errors.append(f"❌ Errore SETTORI [{ticker}]: Somma pesi = {sum(data.values()):.1%}")
                    else:
                        self.sectors[ticker] = data
            
            # --- 2. PAESI ---
            if 'Paesi' in xlsx:
                df = xlsx['Paesi']
                for ticker, group in df.groupby('Ticker'):
                    ticker = str(ticker).strip().upper()
                    data = {}
                    for _, row in group.iterrows():
                        val = float(row['Peso'])
                        data[str(row['Paese']).strip()] = val / 100 if val > 1 else val
                    
                    if abs(sum(data.values()) - 1.0) > 0.01:
                        self.errors.append(f"❌ Errore PAESI [{ticker}]: Somma pesi = {sum(data.values()):.1%}")
                    else:
                        self.geography[ticker] = data
            
            # --- 3. EMITTENTI ---
            if 'Emittenti' in xlsx:
                df = xlsx['Emittenti']
                for _, row in df.iterrows():
                    ticker = str(row['Ticker']).strip().upper()
                    self.issuers[ticker] = str(row['Emittente']).strip()
            
            return len(self.errors) == 0
            
        except Exception as e:
            self.errors.append(f"💥 Errore critico durante la lettura dell'Excel: {e}")
            return False

    def get_data(self, ticker):
        """Recupera tutti i dati per un ticker"""
        ticker = ticker.upper()
        return {
            'sectors': self.sectors.get(ticker, {}),
            'geography': self.geography.get(ticker, {}),
            'issuer': self.issuers.get(ticker, 'N/A')
        }
    
    def list_tickers(self):
        return sorted(list(set(self.sectors.keys()) | set(self.geography.keys())))

# Istanza globale
db_manager = ETFDatabaseManager("Database_ETF.xlsx")

# =============================================================================
# ANALISI PORTAFOGLIO
# =============================================================================

def analyze_portfolio(portfolio_dict, db):
    """Analizza portafoglio usando solo il database fornito"""
    total_weight = sum(portfolio_dict.values())
    if abs(total_weight - 1.0) > 0.01:
        portfolio_dict = {t: w/total_weight for t, w in portfolio_dict.items()}
    
    total_sectors = defaultdict(float)
    total_geo = defaultdict(float)
    total_issuers = defaultdict(float)
    
    missing_data = []

    for ticker, weight in portfolio_dict.items():
        data = db.get_data(ticker)
        
        # Settori
        if data['sectors']:
            for s, sw in data['sectors'].items():
                total_sectors[s] += sw * weight
        else:
            missing_data.append(f"Settori mancanti per {ticker}")
            
        # Geografia
        if data['geography']:
            for p, pw in data['geography'].items():
                total_geo[p] += pw * weight
        else:
            missing_data.append(f"Geografia mancante per {ticker}")
            
        # Emittente
        total_issuers[data['issuer']] += weight
    
    return {
        'sectors': dict(total_sectors),
        'geography': dict(total_geo),
        'issuers': dict(total_issuers),
        'warnings': missing_data
    }

def plot_portfolio_analysis(analysis_data):
    fig = plt.figure(figsize=(20, 6))
    
    # 1. SETTORI
    ax1 = plt.subplot(1, 3, 1)
    if analysis_data['sectors']:
        sorted_data = dict(sorted(analysis_data['sectors'].items(), key=lambda x: x[1], reverse=True))
        colors = plt.cm.Set3(range(len(sorted_data)))
        ax1.pie(sorted_data.values(), labels=sorted_data.keys(), autopct='%1.1f%%', startangle=90, colors=colors)
    ax1.set_title('🏭 SETTORI', fontsize=14, fontweight='bold', pad=20)
    
    # 2. GEOGRAFIA
    ax2 = plt.subplot(1, 3, 2)
    if analysis_data['geography']:
        sorted_data = dict(sorted(analysis_data['geography'].items(), key=lambda x: x[1], reverse=True))
        colors = plt.cm.Pastel1(range(len(sorted_data)))
        ax2.pie(sorted_data.values(), labels=sorted_data.keys(), autopct='%1.1f%%', startangle=90, colors=colors)
    ax2.set_title('🌍 GEOGRAFIA', fontsize=14, fontweight='bold', pad=20)
    
    # 3. EMITTENTI
    ax3 = plt.subplot(1, 3, 3)
    if analysis_data['issuers']:
        sorted_data = dict(sorted(analysis_data['issuers'].items(), key=lambda x: x[1], reverse=True))
        colors = plt.cm.Set2(range(len(sorted_data)))
        ax3.pie(sorted_data.values(), labels=sorted_data.keys(), autopct='%1.1f%%', startangle=90, colors=colors)
    ax3.set_title('🏢 EMITTENTI', fontsize=14, fontweight='bold', pad=20)
    
    plt.tight_layout()
    plt.show()

# =============================================================================
# DASHBOARD INTERATTIVA
# =============================================================================

class PortfolioDashboard:
    def __init__(self):
        self.portfolio = {}
        self.output = widgets.Output()
        self.log_output = widgets.Output()
        
        # --- WIDGETS ---
        self.ticker_input = widgets.Text(placeholder='es. SWDA.MI', description='Ticker:')
        self.weight_input = widgets.FloatText(value=0.0, description='Peso (%):')
        self.add_btn = widgets.Button(description='➕ Aggiungi', button_style='success', icon='plus')
        
        self.analyze_btn = widgets.Button(description='📊 Analizza Portafoglio', button_style='primary', icon='chart-pie', layout=widgets.Layout(width='100%', height='50px'))
        self.portfolio_list = widgets.Select(options=[], description='Lista:', rows=10, layout=widgets.Layout(width='100%'))
        self.total_label = widgets.HTML(value='<b>Totale: 0.0%</b>')
        self.remove_btn = widgets.Button(description='🗑️ Rimuovi selezionato', button_style='danger', icon='trash')
        
        self.reload_db_btn = widgets.Button(description='🔄 Ricarica Database Excel', button_style='warning', icon='sync')
        
        # Event handlers
        self.add_btn.on_click(self._add_to_portfolio)
        self.remove_btn.on_click(self._remove_from_portfolio)
        self.analyze_btn.on_click(self._analyze_portfolio)
        self.reload_db_btn.on_click(self._reload_database)
        
        # Auto-load all'avvio
        self._reload_database(None)
        
    def _reload_database(self, btn):
        with self.log_output:
            clear_output()
            print("📂 Caricamento database in corso...")
            success = db_manager.load_from_excel()
            
            if db_manager.errors:
                for err in db_manager.errors:
                    print(err)
            
            if success:
                print(f"✅ Database caricato! {len(db_manager.list_tickers())} ETF pronti.")
            else:
                print("⚠️ Il database potrebbe essere incompleto a causa di errori.")

    def _add_to_portfolio(self, btn):
        ticker = self.ticker_input.value.strip().upper()
        weight = self.weight_input.value / 100
        
        if not ticker or weight <= 0: return
        
        if ticker not in db_manager.list_tickers():
            with self.log_output:
                print(f"⚠️ Attenzione: {ticker} non trovato nel database Excel.")
        
        self.portfolio[ticker] = weight
        self._update_portfolio_list()
        self.ticker_input.value = ''; self.weight_input.value = 0.0
    
    def _remove_from_portfolio(self, btn):
        if self.portfolio_list.value:
            ticker = self.portfolio_list.value.split(':')[0].strip()
            if ticker in self.portfolio:
                del self.portfolio[ticker]
                self._update_portfolio_list()
    
    def _update_portfolio_list(self):
        total = sum(self.portfolio.values())
        self.portfolio_list.options = [f"{t}: {w:.1%}" for t, w in self.portfolio.items()]
        color = 'green' if abs(total - 1.0) < 0.01 else 'red'
        self.total_label.value = f'<b style="color:{color}">Totale: {total:.1%}</b>'
    
    def _analyze_portfolio(self, btn):
        if not self.portfolio: return
        with self.output:
            clear_output()
            analysis = analyze_portfolio(self.portfolio, db_manager)
            
            if analysis['warnings']:
                print("⚠️ ATTENZIONE:")
                for w in analysis['warnings']: print(f"  • {w}")
            
            plot_portfolio_analysis(analysis)
            
            print("\n" + "="*50 + "\nRIEPILOGO ALLOCAZIONE\n" + "="*50)
            for cat in ['sectors', 'geography', 'issuers']:
                print(f"\n🔹 {cat.upper()}:")
                sorted_vals = sorted(analysis[cat].items(), key=lambda x: x[1], reverse=True)
                for k, v in sorted_vals[:10]:
                    print(f"  • {k:.<30} {v:>6.2%}")

    def display(self):
        ui = widgets.VBox([
            widgets.HTML("<h1>🚀 Dashboard Portafoglio (Excel Database)</h1>"),
            self.log_output,
            widgets.HBox([
                widgets.VBox([
                    widgets.HTML("<b>➕ Aggiungi ETF</b>"),
                    self.ticker_input, self.weight_input, self.add_btn
                ], layout=widgets.Layout(padding='10px', border='1px solid #eee', width='30%')),
                widgets.VBox([
                    widgets.HTML("<b>📋 Portafoglio Attuale</b>"),
                    self.portfolio_list, self.total_label, self.remove_btn
                ], layout=widgets.Layout(padding='10px', border='1px solid #eee', width='40%')),
                widgets.VBox([
                    widgets.HTML("<b>⚙️ Opzioni</b>"),
                    self.reload_db_btn,
                    self.analyze_btn
                ], layout=widgets.Layout(padding='10px', border='1px solid #eee', width='30%'))
            ]),
            self.output
        ])
        display(ui)

# Avvio
dashboard = PortfolioDashboard()
dashboard.display()
