import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import yfinance as yf
from collections import defaultdict
import os
import json
import numpy as np
import networkx as nx
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import date, timedelta, datetime
from scipy.optimize import minimize as sp_minimize
from scipy.stats import norm as sp_norm

# =============================================================================
# CONFIGURAZIONE PAGINA
# =============================================================================
st.set_page_config(page_title="Portfolio Insights PRO", page_icon="📊", layout="wide")

st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600&display=swap');
    html, body, [class*="css"] { font-family: 'Outfit', sans-serif; font-size: 18px; }
    .stApp { background: radial-gradient(circle at top left, #1a202c, #0d1117); color: #e2e8f0; }
    [data-testid="stSidebarNav"] { display: none; }
    .main-card {
        background: rgba(30, 41, 59, 0.7);
        backdrop-filter: blur(15px);
        border-radius: 20px;
        padding: 25px;
        box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.3);
        border: 1px solid rgba(255, 255, 255, 0.1);
        margin-bottom: 20px;
    }
    .stMetric { background: rgba(255, 255, 255, 0.05); border-radius: 10px; padding: 15px; }
    .stButton>button { border-radius: 12px; font-weight: 600; background: linear-gradient(135deg, #3182ce 0%, #2c5282 100%); color: white; border: none; }
</style>
""", unsafe_allow_html=True)

# =============================================================================
# DATA LOGIC & UTILS
# =============================================================================
def save_json(name, data):
    with open(name, 'w') as f: json.dump(data, f)
def load_json(name, default):
    if os.path.exists(name):
        try:
            with open(name, 'r') as f: return json.load(f)
        except: return default
    return default

def translate_country(n):
    m = {
        "Stati Uniti": "United States", "USA": "United States",
        "Giappone": "Japan", "Regno Unito": "United Kingdom", "UK": "United Kingdom",
        "Gran Bretagna": "United Kingdom", "Francia": "France", "Germania": "Germany",
        "Cina": "China", "Canada": "Canada", "Svizzera": "Switzerland", "Australia": "Australia",
        "India": "India", "Taiwan": "Taiwan", "Corea del Sud": "South Korea", "Corea": "South Korea",
        "Brasile": "Brazil", "Olanda": "Netherlands", "Paesi Bassi": "Netherlands",
        "Svezia": "Sweden", "Danimarca": "Denmark", "Spagna": "Spain", "Italia": "Italy",
        "Hong Kong": "Hong Kong", "Singapore": "Singapore", "Finlandia": "Finland",
        "Norvegia": "Norway", "Irlanda": "Ireland", "Belgio": "Belgium", "Austria": "Austria",
        "Israele": "Israel", "Messico": "Mexico", "Sudafrica": "South Africa"
    }
    return m.get(n, n)

class ETFDatabaseManager:
    def __init__(self, filename="Database_ETF.xlsx"):
        self.filename = filename; self.sectors = {}; self.geography = {}; self.issuers = {}
    def load(self):
        if not os.path.exists(self.filename): return False
        try:
            xlsx = pd.read_excel(self.filename, sheet_name=None)
            if 'Settori' in xlsx:
                for t, g in xlsx['Settori'].groupby('Ticker'): self.sectors[str(t).upper()] = {str(r['Settore']): float(r['Peso'])/100 if float(r['Peso']) > 1 else float(r['Peso']) for _, r in g.iterrows()}
            if 'Paesi' in xlsx:
                for t, g in xlsx['Paesi'].groupby('Ticker'): self.geography[str(t).upper()] = {str(r['Paese']): float(r['Peso'])/100 if float(r['Peso']) > 1 else float(r['Peso']) for _, r in g.iterrows()}
            if 'Emittenti' in xlsx:
                for _, r in xlsx['Emittenti'].iterrows(): self.issuers[str(r['Ticker']).upper()] = str(r['Emittente'])
            return True
        except: return False
    def list_tickers(self): return sorted(list(set(self.sectors.keys()) | set(self.geography.keys()) | set(self.issuers.keys())))

# =============================================================================
# PAGINA 1: MONITORAGGIO PORTAFOGLIO
# =============================================================================

def page_dashboard():
    db = ETFDatabaseManager("Database_ETF.xlsx"); db.load()
    if 'portfolio' not in st.session_state:
        conf = load_json("portfolio_config.json", {'portfolio': [], 'start_date': (date.today()-timedelta(365)).strftime("%Y-%m-%d")})
        st.session_state.portfolio = pd.DataFrame(conf['portfolio'])
        st.session_state.start_date = datetime.strptime(conf['start_date'], "%Y-%m-%d").date()

    with st.sidebar:
        st.markdown("---"); st.header("🛠️ Dashboard Admin")
        if st.button("💾 Salva Default", type="primary", use_container_width=True):
            save_json("portfolio_config.json", {'portfolio': st.session_state.portfolio.to_dict(orient='records'), 'start_date': st.session_state.start_date.strftime("%Y-%m-%d")}); st.toast("Salvato!")
        with st.expander("➕ Aggiungi Asset"):
            av = db.list_tickers(); nt = st.selectbox("Dal DB", [""] + av); mt = st.text_input("Manuale", "").upper()
            t = mt if mt else nt; w = st.number_input("Peso (%)", 0.0, 100.0, 0.0)
            if st.button("Aggiungi") and t and w > 0:
                st.session_state.portfolio = pd.concat([st.session_state.portfolio, pd.DataFrame({'Ticker':[t], 'Peso (%)':[w]})], ignore_index=True); st.rerun()
        if st.button("🗑️ Svuota Tutto", use_container_width=True): st.session_state.portfolio = pd.DataFrame(columns=['Ticker', 'Peso (%)']); st.rerun()

    st.title("🛡️ Monitoraggio Portafoglio")
    total_p = st.session_state.portfolio['Peso (%)'].sum()
    st.markdown(f"<div class='main-card' style='text-align:center'><h3>Peso Totale</h3><h1>{total_p:.1f}%</h1></div>", unsafe_allow_html=True)
    st.session_state.portfolio = st.data_editor(st.session_state.portfolio, num_rows="dynamic", use_container_width=True)

    if not st.session_state.portfolio.empty and abs(total_p - 100) < 5.0:
        p_dict = {r['Ticker']: r['Peso (%)']/100 for _, r in st.session_state.portfolio.iterrows()}
        t_sec, t_geo, t_iss = defaultdict(float), defaultdict(float), defaultdict(float)
        for t, w in p_dict.items():
            if t in db.sectors:
                for s, sw in db.sectors[t].items(): t_sec[s] += sw * w
            if t in db.geography:
                for p, pw in db.geography[t].items(): t_geo[p] += pw * w
            t_iss[db.issuers.get(t, "N/A")] += w
        
        st.markdown("---"); c1, c2 = st.columns(2)
        c1.plotly_chart(px.pie(pd.DataFrame(t_sec.items(), columns=['A','V']), values='V', names='A', hole=0.6, title="Settori", template="plotly_dark").update_layout(paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)
        c2.plotly_chart(px.pie(pd.DataFrame(t_iss.items(), columns=['A','V']), values='V', names='A', hole=0.6, title="Emittenti", template="plotly_dark").update_layout(paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)
        
        geo_df = pd.DataFrame(t_geo.items(), columns=['P','W']); geo_df['C'] = geo_df['P'].apply(translate_country)
        st.plotly_chart(px.choropleth(geo_df, locations="C", locationmode='country names', color="W", template="plotly_dark", title="Geografia Mondiale", height=600).update_layout(paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)

        st.markdown("---"); st.write("## 📈 Serie Storica Normalizzata")
        sd = st.date_input("Inizio Analisi:", value=st.session_state.start_date); st.session_state.start_date = sd
        
        try:
            tkrs = list(p_dict.keys()); data = yf.download(tkrs, start=sd)['Close']
            if isinstance(data, pd.Series): data = data.to_frame(); data.columns = tkrs
            data = data.fillna(method='ffill').dropna()
            norm = (data / data.iloc[0]) * 100
            pf = sum(norm[t] * p_dict[t] for t in norm.columns)
            
            fig_perf = go.Figure()
            for t in tkrs:
                fig_perf.add_trace(go.Scatter(x=norm.index, y=norm[t], name=t, line=dict(width=1.5), opacity=0.6))
            fig_perf.add_trace(go.Scatter(x=pf.index, y=pf.values, name="📦 Portafoglio", line=dict(color='#48bb78', width=4)))
            fig_perf.add_hline(y=100, line_dash="dot", line_color="gray", opacity=0.4)
            fig_perf.update_layout(template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)', title="Prezzi Normalizzati (Base 100)", yaxis_title="Valore", legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig_perf, use_container_width=True)
            
            rp = pf.pct_change().dropna(); vl = rp.std()*np.sqrt(252); mdd = ((pf - pf.cummax())/pf.cummax()).min()
            m1, m2, m3, m4 = st.columns(4); m1.metric("Volatilità Ann.", f"{vl:.2%}"); m2.metric("Sharpe Ratio", f"{(rp.mean()*252)/vl:.2f}"); m3.metric("Max Drawdown", f"{mdd:.2%}"); m4.metric("Rendimento", f"{(pf.iloc[-1]-100):.2f}%")
        except: st.warning("Dati yfinance temporaneamente non disponibili.")

# =============================================================================
# PAGINA 2: TRACKING ETF
# =============================================================================

def page_benchmark():
    st.title("🎯 Tracking ETF")
    db = ETFDatabaseManager("Database_ETF.xlsx"); db.load()
    dp = "Dati indici"; indices = [f.replace(".csv", "") for f in os.listdir(dp) if f.endswith(".csv")]
    col1, col2 = st.columns([1, 2])
    with col1:
        st.markdown('<div class="main-card">', unsafe_allow_html=True)
        sel_bn = st.selectbox("Indice Benchmark", indices)
        etfs = st.multiselect("Asset dal DB", db.list_tickers()); manual = st.text_input("Asset Manuali (es. QQQ, SPY)")
        tkrs = list(set([t.strip() for t in manual.split(",") if t.strip()] + etfs)); win = st.slider("Mesi Correlazione", 1, 24, 12)
        btn = st.button("Esegui Analisi", type="primary", use_container_width=True)
        st.markdown('</div>', unsafe_allow_html=True)
    if btn and tkrs:
        try:
            dfb = pd.read_csv(os.path.join(dp, f"{sel_bn}.csv"))
            dfb['Date'] = pd.to_datetime(dfb.iloc[:, 0], format='%m/%Y') + pd.offsets.MonthEnd(0); dfb.set_index('Date', inplace=True); dfb = dfb.iloc[:,[0]]; dfb.columns=['BENCH']
            raw = yf.download(tkrs, start=dfb.index.min(), end=dfb.index.max())['Close']
            if isinstance(raw, pd.Series): raw = raw.to_frame(); raw.columns = tkrs
            comb = pd.concat([raw.resample('ME').last(), dfb], axis=1).dropna(); rets = comb.pct_change().dropna()
            
            st.table(pd.DataFrame([{'Ticker': t, 'TD (Ann)': f"{(rets[t]-rets['BENCH']).mean()*12:+.2%}", 'TE (Ann)': f"{(rets[t]-rets['BENCH']).std()*np.sqrt(12):.2%}"} for t in tkrs]))
            st.markdown("### 🌡️ Correlazione & Tracking")
            st.plotly_chart(px.imshow(rets.corr(), text_auto=".2f", color_continuous_scale='RdBu_r', template="plotly_dark").update_layout(paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)
            f_corr = go.Figure()
            for t in tkrs: f_corr.add_trace(go.Scatter(x=rets.index, y=rets[t].rolling(win).corr(rets['BENCH']), name=t))
            st.plotly_chart(f_corr.update_layout(title=f"Corr. Rolling {win}m", template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)
            st.plotly_chart(px.line((comb/comb.iloc[0]*100), template="plotly_dark", title="Crescita Relativa").update_layout(paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)
        except: st.error("Errore nel recupero dati.")

# =============================================================================
# PAGINA 3: OTTIMIZZAZIONE PORTAFOGLIO (MST + Markowitz)
# =============================================================================

def page_quantitative():
    st.title("⚖️ Ottimizzazione Portafoglio")
    dp = "Dati indici"; all_indices = [f.replace(".csv", "") for f in os.listdir(dp) if f.endswith(".csv")]
    conf = load_json("markowitz_config.json", {'assets': ["MSCI WORLD", "GOLD", "MSCI EMERGING MARKETS"], 'n_sim': 10000})

    col_set, col_plot = st.columns([1, 2])
    with col_set:
        st.markdown('<div class="main-card">', unsafe_allow_html=True)
        selected_assets = st.multiselect("Universi Investibili", all_indices, default=[a for a in conf['assets'] if a in all_indices])
        n_sim = st.slider("Simulazioni Monte Carlo", 1000, 100000, conf['n_sim'])
        c1, c2 = st.columns(2)
        with c1: run_btn = st.button("🚀 Ottimizza", type="primary", use_container_width=True)
        with c2: 
            if st.button("💾 Salva Default", use_container_width=True): save_json("markowitz_config.json", {'assets': selected_assets, 'n_sim': n_sim}); st.toast("Salvato!")
        st.markdown('</div>', unsafe_allow_html=True)

    if (run_btn or 'mark_results' in st.session_state) and len(selected_assets) > 1:
        if run_btn:
            with st.spinner("Calcolo Frontiera Efficiente..."):
                try:
                    l_df = []
                    for a in selected_assets:
                        df = pd.read_csv(os.path.join(dp, f"{a}.csv"))
                        df['Date'] = pd.to_datetime(df.iloc[:,0], format='%m/%Y')+pd.offsets.MonthEnd(0); df.set_index('Date',inplace=True); df=df.iloc[:,[0]]; df.columns=[a]
                        l_df.append(df)
                    combined = pd.concat(l_df, axis=1).dropna(); returns = combined.pct_change().dropna()
                    mean_rets = (1+returns.mean())**12-1; cov = returns.cov()*12
                    res = []; w_rec = []; n_assets = len(selected_assets)
                    for _ in range(n_sim):
                        w = np.random.dirichlet(np.ones(n_assets)*0.3)
                        rp = np.dot(mean_rets, w); sdp = np.sqrt(np.dot(w.T, np.dot(cov, w))); sh = rp/sdp
                        res.append([rp, sdp, sh]); w_rec.append(w)
                    # --- Frontiera efficiente via ottimizzazione ---
                    def min_vol(target_r):
                        cons = ({'type':'eq','fun':lambda w: np.sum(w)-1}, {'type':'eq','fun':lambda w: np.dot(mean_rets,w)-target_r})
                        bnd = tuple((0,1) for _ in range(n_assets))
                        r = sp_minimize(lambda w: np.sqrt(np.dot(w.T, np.dot(cov,w))), np.ones(n_assets)/n_assets, method='SLSQP', bounds=bnd, constraints=cons)
                        return r if r.success else None
                    r_min, r_max = mean_rets.min(), mean_rets.max()
                    targets = np.linspace(r_min, r_max, 80)
                    eff_r, eff_v = [], []
                    for tr in targets:
                        sol = min_vol(tr)
                        if sol: eff_v.append(np.sqrt(np.dot(sol.x.T, np.dot(cov, sol.x)))); eff_r.append(tr)
                    st.session_state.mark_results = {'sim_frame': pd.DataFrame(res, columns=['R','V','S']), 'w_rec': w_rec, 'returns': returns, 'assets': selected_assets, 'mean_rets': mean_rets, 'cov': cov, 'eff_r': eff_r, 'eff_v': eff_v}
                except Exception as e: st.error(f"Errore: {e}"); return

        mr = st.session_state.mark_results; sim_frame = mr['sim_frame']; ibs = sim_frame['S'].idxmax(); imv = sim_frame['V'].idxmin(); imr = sim_frame['R'].idxmax()
        
        fig = px.scatter(sim_frame, x='V', y='R', color='S', template='plotly_dark', title="Frontiera Efficiente", labels={'V':'Volatilità','R':'Rendimento','S':'Sharpe'})
        fig.update_traces(marker=dict(size=3, opacity=0.5))
        # Curva frontiera efficiente
        if 'eff_r' in mr and mr['eff_r']:
            fig.add_trace(go.Scatter(x=mr['eff_v'], y=mr['eff_r'], mode='lines', line=dict(color='white', width=3, dash='dot'), name='Frontiera Eff.'))
        # Singoli asset
        m_r = mr.get('mean_rets', None); cov_m = mr.get('cov', None)
        if m_r is not None:
            for a in mr['assets']:
                fig.add_trace(go.Scatter(x=[np.sqrt(cov_m.loc[a,a])], y=[m_r[a]], mode='markers+text', text=[a], textposition='top center', marker=dict(size=12, symbol='diamond', color='white', line=dict(width=1,color='gray')), name=a, textfont=dict(color='white',size=10)))
        # Marker portafogli chiave
        fig.add_trace(go.Scatter(x=[sim_frame.iloc[ibs]['V']], y=[sim_frame.iloc[ibs]['R']], mode='markers', marker=dict(size=20, color='cyan', symbol='star'), name="Best Sharpe"))
        fig.add_trace(go.Scatter(x=[sim_frame.iloc[imv]['V']], y=[sim_frame.iloc[imv]['R']], mode='markers', marker=dict(size=16, color='magenta', symbol='star'), name="Min Volatilità"))
        fig.add_trace(go.Scatter(x=[sim_frame.iloc[imr]['V']], y=[sim_frame.iloc[imr]['R']], mode='markers', marker=dict(size=16, color='lime', symbol='star'), name="Max Rendimento"))
        st.plotly_chart(fig.update_layout(paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)
        
        c1, c2, c3 = st.columns(3)
        def box(col, title, idx, color):
            with col:
                st.markdown(f'<div class="main-card" style="border-top:5px solid {color}">', unsafe_allow_html=True); st.write(f"#### {title}")
                st.write(f"RP: **{sim_frame.iloc[idx]['R']:.2%}** | Sigma: **{sim_frame.iloc[idx]['V']:.2%}**")
                st.write("\n".join([f"**{a}**: {p:.1%}" for a, p in zip(mr['assets'], mr['w_rec'][idx])])); st.markdown('</div>', unsafe_allow_html=True)
        box(c1, "🔵 Best Sharpe", ibs, "cyan"); box(c2, "🟢 Max Ret", imr, "green"); box(c3, "🟣 Min Vol", imv, "magenta")
        
        st.markdown("---")
        if st.checkbox("🕸️ Analisi Minimum Spanning Tree (MST) — con pesi Best Sharpe"):
            returns = mr['returns']
            w_bs = mr['w_rec'][ibs]
            assets = mr['assets']
            
            weighted_returns = returns.copy()
            for i, a in enumerate(assets):
                weighted_returns[a] = returns[a] * w_bs[i]
            
            corr = weighted_returns.corr(); dist = np.sqrt(2*(1-corr))
            G = nx.from_numpy_array(dist.values); G = nx.relabel_nodes(G, dict(enumerate(assets)))
            mst = nx.minimum_spanning_tree(G, weight='weight')
            ntl = sum(d['weight'] for u,v,d in mst.edges(data=True))/(len(mst.nodes)-1)
            eigen = nx.eigenvector_centrality_numpy(mst, weight='weight')
            between = nx.betweenness_centrality(mst, weight='weight')
            
            mc1, mc2 = st.columns([2,1])
            with mc1:
                fig_mst, ax = plt.subplots(figsize=(10,7)); fig_mst.patch.set_facecolor('#0d1117'); ax.set_facecolor('#0d1117')
                pos = nx.kamada_kawai_layout(mst)
                nx.draw(mst, pos, with_labels=True, ax=ax, node_size=[v*6000 for v in eigen.values()], node_color='#3182ce', edge_color='#4a5568', width=2, font_color='white', font_weight='bold', font_size=10)
                ax.set_title("MST (pesato Best Sharpe)", color='white', fontsize=14, pad=15)
                st.pyplot(fig_mst)
            with mc2:
                st.markdown('<div class="main-card">', unsafe_allow_html=True)
                st.write(f"**NTL:** {ntl:.4f}")
                st.info("NTL basso → mercato correlato. NTL alto → buona diversificazione.")
                st.markdown("---")
                st.write("#### Centralità di Mercato")
                df_m = pd.DataFrame({'Influenza': pd.Series(eigen), 'Ponte': pd.Series(between)}).sort_values('Influenza', ascending=False)
                st.dataframe(df_m.style.format("{:.2f}"), use_container_width=True)
                st.markdown('</div>', unsafe_allow_html=True)

# =============================================================================
# PAGINA 4: MODELLI QUANTITATIVI
# =============================================================================

def page_models():
    st.title("🔬 Modelli Quantitativi")
    dp = "Dati indici"; all_idx = [f.replace(".csv", "") for f in os.listdir(dp) if f.endswith(".csv")]

    st.markdown('<div class="main-card">', unsafe_allow_html=True)
    c1, c2, c3 = st.columns(3)
    with c1:
        sel_a = st.multiselect("Asset", all_idx, default=["MSCI WORLD"], key="mod_a")
        pesi_m = {}
        for a in sel_a:
            pesi_m[a] = st.number_input(f"Peso {a}", 0, 100, 100 if len(sel_a) == 1 else 0, key=f"mw_{a}")
    with c2:
        model = st.selectbox("Modello", ["GARCH + GBM", "GBM Semplice", "Bootstrap"])
        block_sz = 1
        if model == "Bootstrap":
            block_sz = st.slider("Dim. Blocco (mesi)", 1, 12, 1, help="1 = i.i.d., >1 = block bootstrap")
        depth = st.selectbox("Profondità Training", ["MAX", "20 anni", "15 anni", "10 anni", "5 anni"])
    with c3:
        horizon = st.slider("Orizzonte (mesi)", 12, 120, 60)
        n_sim = st.slider("N. Simulazioni", 1000, 50000, 10000, step=1000)
        do_bt = st.checkbox("📊 Attiva Backtest")
        bt_months = 24
        if do_bt:
            bt_months = st.slider("Mesi di Test", 12, 60, 24)
    run_btn = st.button("🚀 Simula", type="primary", use_container_width=True)
    st.markdown('</div>', unsafe_allow_html=True)

    tot_w = sum(pesi_m.values())
    if run_btn and sel_a and tot_w == 100:
        with st.spinner("Elaborazione modello..."):
            try:
                l_df = []
                for a in sel_a:
                    df = pd.read_csv(os.path.join(dp, f"{a}.csv"))
                    df['Date'] = pd.to_datetime(df.iloc[:, 0], format='%m/%Y') + pd.offsets.MonthEnd(0)
                    df.set_index('Date', inplace=True); df = df.iloc[:, [0]]; df.columns = [a]
                    l_df.append(df)
                comb = pd.concat(l_df, axis=1).dropna()
                if depth != "MAX":
                    yrs = int(depth.split()[0])
                    comb = comb[comb.index >= comb.index[-1] - pd.DateOffset(years=yrs)]
                log_r = np.log(comb / comb.shift(1)).dropna()
                w_arr = np.array([pesi_m[a] / 100 for a in sel_a])
                port_r = (log_r * w_arr).sum(axis=1)

                test_r = None
                if do_bt:
                    train_r = port_r.iloc[:-bt_months].values
                    test_r = port_r.iloc[-bt_months:].values
                else:
                    train_r = port_r.values
                mu = train_r.mean()

                model_info = ""
                if model == "GARCH + GBM":
                    r100 = train_r * 100
                    def neg_ll(params, rets):
                        om, al, be = params
                        if om <= 1e-6 or al < 0 or be < 0 or (al + be >= 1): return 1e10
                        n = len(rets); s2 = np.zeros(n); s2[0] = np.var(rets)
                        for t in range(1, n): s2[t] = om + al * rets[t-1]**2 + be * s2[t-1]
                        s2 = np.maximum(s2, 1e-10)
                        return 0.5 * np.sum(np.log(2 * np.pi) + np.log(s2) + rets**2 / s2)
                    res = sp_minimize(neg_ll, [0.01, 0.05, 0.90], args=(r100,),
                                      method='SLSQP', bounds=((1e-6, None), (0, 0.5), (0, 0.99)))
                    om, al, be = res.x
                    s2_t = np.zeros(len(r100)); s2_t[0] = np.var(r100)
                    for t in range(1, len(r100)): s2_t[t] = om + al * r100[t-1]**2 + be * s2_t[t-1]
                    sigmas = []
                    nxt = om + al * r100[-1]**2 + be * s2_t[-1]
                    sigmas.append(np.sqrt(max(nxt, 1e-10)) / 100)
                    for _ in range(1, horizon):
                        nxt = om + (al + be) * nxt
                        sigmas.append(np.sqrt(max(nxt, 1e-10)) / 100)
                    sigmas = np.array(sigmas)
                    paths = np.zeros((n_sim, horizon + 1)); paths[:, 0] = 1.0
                    for i in range(n_sim):
                        z = np.random.normal(size=horizon)
                        for t in range(horizon):
                            paths[i, t+1] = paths[i, t] * np.exp((mu - 0.5 * sigmas[t]**2) + sigmas[t] * z[t])
                    model_info = f"ω={om:.4f}, α={al:.4f}, β={be:.4f}"

                elif model == "GBM Semplice":
                    sigma = train_r.std()
                    paths = np.zeros((n_sim, horizon + 1)); paths[:, 0] = 1.0
                    for i in range(n_sim):
                        z = np.random.normal(size=horizon)
                        for t in range(horizon):
                            paths[i, t+1] = paths[i, t] * np.exp((mu - 0.5 * sigma**2) + sigma * z[t])
                    model_info = f"μ={mu:.4f}, σ={sigma:.4f}"

                else:  # Bootstrap
                    n_hist = len(train_r)
                    paths = np.zeros((n_sim, horizon + 1)); paths[:, 0] = 1.0
                    for i in range(n_sim):
                        if block_sz <= 1:
                            sampled = np.random.choice(train_r, size=horizon, replace=True)
                        else:
                            sampled = []
                            while len(sampled) < horizon:
                                s0 = np.random.randint(0, max(n_hist - block_sz, 1))
                                sampled.extend(train_r[s0:s0 + block_sz].tolist())
                            sampled = np.array(sampled[:horizon])
                        for t in range(horizon):
                            paths[i, t+1] = paths[i, t] * np.exp(sampled[t])
                    model_info = f"Block={block_sz}, Obs={n_hist}"

                p5, p25, p50, p75, p95 = np.percentile(paths, [5, 25, 50, 75, 95], axis=0)
                t_ax = np.arange(horizon + 1)
                fig = go.Figure()
                fig.add_trace(go.Scatter(x=t_ax, y=p95, mode='lines', line=dict(width=0), showlegend=False))
                fig.add_trace(go.Scatter(x=t_ax, y=p5, fill='tonexty', fillcolor='rgba(49,130,206,0.12)', mode='lines', line=dict(width=0), name='IC 90%'))
                fig.add_trace(go.Scatter(x=t_ax, y=p75, mode='lines', line=dict(width=0), showlegend=False))
                fig.add_trace(go.Scatter(x=t_ax, y=p25, fill='tonexty', fillcolor='rgba(49,130,206,0.25)', mode='lines', line=dict(width=0), name='IC 50%'))
                fig.add_trace(go.Scatter(x=t_ax, y=p50, mode='lines', line=dict(color='cyan', width=3), name='Mediana'))
                fig.add_hline(y=1.0, line_dash="dot", line_color="red", opacity=0.5)
                fig.update_layout(template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)',
                                  title=f"Fan Chart — {model}", yaxis_title="Valore (Base 1.0)", xaxis_title="Mesi")
                st.plotly_chart(fig, use_container_width=True)

                finals = paths[:, -1]; total_ret = finals - 1
                ann_ret = (finals ** (12 / horizon)) - 1
                ann_vol = total_ret.std() * np.sqrt(12 / horizon)
                var5 = np.percentile(total_ret, 5)
                cvar5 = total_ret[total_ret <= var5].mean()
                p_loss = (finals < 1).mean()
                st.markdown('<div class="main-card">', unsafe_allow_html=True)
                st.write(f"#### 📊 Statistiche — {model}")
                st.caption(f"Parametri: `{model_info}`")
                s1, s2, s3, s4, s5 = st.columns(5)
                s1.metric("Rend. Medio Ann.", f"{ann_ret.mean():.2%}")
                s2.metric("Vol. Ann.", f"{ann_vol:.2%}")
                s3.metric("VaR (5%)", f"{var5:.2%}")
                s4.metric("CVaR (5%)", f"{cvar5:.2%}")
                s5.metric("P(Perdita)", f"{p_loss:.1%}")
                st.markdown('</div>', unsafe_allow_html=True)

                st.plotly_chart(px.histogram(x=total_ret, nbins=80, template="plotly_dark",
                                             title="Distribuzione Rendimenti Finali").update_layout(
                    paper_bgcolor='rgba(0,0,0,0)', xaxis_tickformat='.0%', xaxis_title='Rendimento Totale',
                    yaxis_title='Frequenza').update_traces(marker_color='#3182ce'), use_container_width=True)

                if do_bt and test_r is not None:
                    st.markdown("---"); st.write("### 🔍 Backtest")
                    bt_len = min(len(test_r), horizon)
                    actual_cum = np.concatenate([[1.0], np.exp(np.cumsum(test_r[:bt_len]))])
                    bt_t = np.arange(bt_len + 1)
                    fig_bt = go.Figure()
                    fig_bt.add_trace(go.Scatter(x=bt_t, y=p95[:bt_len+1], mode='lines', line=dict(width=0), showlegend=False))
                    fig_bt.add_trace(go.Scatter(x=bt_t, y=p5[:bt_len+1], fill='tonexty', fillcolor='rgba(49,130,206,0.15)', mode='lines', line=dict(width=0), name='IC 90%'))
                    fig_bt.add_trace(go.Scatter(x=bt_t, y=p50[:bt_len+1], mode='lines', line=dict(color='cyan', width=2, dash='dot'), name='Mediana'))
                    fig_bt.add_trace(go.Scatter(x=bt_t, y=actual_cum, mode='lines', line=dict(color='#f6ad55', width=3), name='Reale'))
                    fig_bt.add_hline(y=1.0, line_dash="dot", line_color="gray", opacity=0.3)
                    fig_bt.update_layout(template="plotly_dark", paper_bgcolor='rgba(0,0,0,0)', title="Previsione vs Realtà", yaxis_title="Valore", xaxis_title="Mesi")
                    st.plotly_chart(fig_bt, use_container_width=True)
                    sim_m_r = np.log(paths[:, 1:bt_len+1] / paths[:, :bt_len])
                    var_m = np.percentile(sim_m_r, 5, axis=0)
                    viols = test_r[:bt_len] < var_m
                    n_vi = viols.sum(); vr = n_vi / bt_len * 100
                    status = "✅ OTTIMALE" if abs(vr - 5) < 2.5 else "⚠️ DA REVISIONARE"
                    st.markdown('<div class="main-card">', unsafe_allow_html=True)
                    st.write("#### Audit Modello")
                    v1, v2, v3 = st.columns(3)
                    v1.metric("Violazioni VaR", f"{n_vi}/{bt_len}")
                    v2.metric("Tasso", f"{vr:.1f}% (target: 5%)")
                    v3.metric("Giudizio", status)
                    st.markdown('</div>', unsafe_allow_html=True)
            except Exception as e:
                st.error(f"Errore: {e}")
    elif run_btn:
        st.warning("Configura asset e verifica che i pesi sommino a 100%.")

# =============================================================================
# PAGINA 5: SIMULAZIONE PAC
# =============================================================================

def page_pac_simulation():
    st.title("💰 Simulazione PAC")
    dp = "Dati indici"; all_indices = [f.replace(".csv", "") for f in os.listdir(dp) if f.endswith(".csv")]
    conf = load_json("pac_config.json", {'anni': 10, 'quota': 500, 'attiva_s2': False, 's1_assets': ["MSCI WORLD"], 's1_pesi': {"MSCI WORLD": 100}, 's2_assets': ["GOLD"], 's2_pesi': {"GOLD": 100}})

    st.markdown('<div class="main-card">', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    with c1: anni = st.slider("Durata (Anni)", 1, 20, conf['anni'])
    with c2: quota = st.number_input("Quota Mensile (€)", 10, 10000, conf['quota'])
    st.markdown('</div>', unsafe_allow_html=True)

    col_s1, col_s2 = st.columns(2)
    with col_s1:
        st.markdown('<div class="main-card">', unsafe_allow_html=True); st.write("### 📋 Strategia 1")
        as1 = st.multiselect("Asset S1", all_indices, default=[a for a in conf['s1_assets'] if a in all_indices])
        ps1 = {a: st.number_input(f"Peso {a} (S1)", 0, 100, conf['s1_pesi'].get(a, 0)) for a in as1}
        st.markdown('</div>', unsafe_allow_html=True)
    with col_s2:
        st.markdown('<div class="main-card">', unsafe_allow_html=True); att2 = st.checkbox("📊 Confronto", value=conf['attiva_s2'])
        if att2:
            as2 = st.multiselect("Asset S2", all_indices, default=[a for a in conf['s2_assets'] if a in all_indices])
            ps2 = {a: st.number_input(f"Peso {a} (S2)", 0, 100, conf['s2_pesi'].get(a, 0)) for a in as2}
        else: ps2 = {}
        st.markdown('</div>', unsafe_allow_html=True)

    c_run, c_save = st.columns(2)
    with c_run: run = st.button("🚀 Simula PAC", type="primary", use_container_width=True)
    with c_save: 
        if st.button("💾 Salva Default", use_container_width=True):
            save_json("pac_config.json", {'anni': anni, 'quota': quota, 'attiva_s2': att2, 's1_assets': as1, 's1_pesi': ps1, 's2_assets': as2 if att2 else [], 's2_pesi': ps2 if att2 else {}}); st.toast("Salvato!")

    if run:
        with st.spinner("Simulazione..."):
            try:
                def run_pac(assets, weights):
                    l = [pd.read_csv(os.path.join(dp, f"{a}.csv")).assign(Date=lambda x:pd.to_datetime(x.iloc[:,0], format='%m/%Y')+pd.offsets.MonthEnd(0)).set_index('Date').iloc[:,[0]].rename(columns={pd.read_csv(os.path.join(dp, f"{a}.csv")).columns[1]:a}) for a in assets]
                    rv = (pd.concat(l, axis=1).dropna().pct_change().dropna()[assets] * np.array([weights[a]/100 for a in assets])).sum(axis=1).values
                    nm = 12*anni; np_ = len(rv)-nm
                    if np_<=0: return None, None
                    paths, mdds = [], []
                    for t in range(np_):
                        rw = rv[t:t+nm]; p = np.zeros(nm); p[0]=quota
                        for i in range(1, nm): p[i] = p[i-1]*(1+rw[i])+quota
                        paths.append(p); ps = pd.Series(p); mdds.append(((ps-ps.cummax())/ps.cummax()).min())
                    return pd.DataFrame(paths).T, np.array(mdds)

                p1, m1 = run_pac(as1, ps1)
                if p1 is not None:
                    fig_paths = px.line(p1, template="plotly_dark", title="Percorsi S1")
                    fig_paths.add_hline(y=quota*12*anni, line_dash="dash", line_color="red", annotation_text="Capitale Investito")
                    st.plotly_chart(fig_paths.update_layout(showlegend=False, paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)
                    f1 = p1.iloc[-1]; inv = quota*12*anni
                    mr1, mr2, mr3 = st.columns(3); mr1.metric("Investito", f"{inv:,.0f}€"); mr2.metric("Media Finale", f"{f1.mean():,.0f}€"); mr3.metric("5° Quantile", f"{np.percentile(f1,5):,.0f}€")
                    if att2:
                        p2, m2 = run_pac(as2, ps2)
                        if p2 is not None:
                            st.markdown("---"); st.write("## ⚖️ Confronto Strategie")
                            c1, c2 = (p1.iloc[-1]/inv)**(1/anni)-1, (p2.iloc[-1]/inv)**(1/anni)-1
                            ml = min(len(c1), len(c2)); dfc = pd.DataFrame({'S1':c1.values[:ml], 'S2':c2.values[:ml]})
                            cc1, cc2 = st.columns(2)
                            with cc1: st.plotly_chart(px.line(dfc, template="plotly_dark", title="CAGR Scenari").update_layout(paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)
                            with cc2: st.plotly_chart(px.histogram(dfc.melt(), x='value', color='variable', barmode='overlay', template="plotly_dark").update_layout(paper_bgcolor='rgba(0,0,0,0)'), use_container_width=True)
                            
                            def box_an(col, title, cv, mv):
                                with col:
                                    st.markdown('<div class="main-card">', unsafe_allow_html=True); st.write(f"#### {title}")
                                    st.write(f"CAGR: **{cv.mean():.2%}** | Sigma: **{cv.std():.2%}** | MDD: **{mv.mean():.2%}**")
                                    st.write(f"VaR(5%): **{np.percentile(cv,5):.2%}** | CVaR: **{cv[cv<=np.percentile(cv,5)].mean():.2%}**")
                                    st.markdown('</div>', unsafe_allow_html=True)
                            b1, b2 = st.columns(2); box_an(b1, "S1", c1, m1); box_an(b2, "S2", c2, m2)
            except Exception as e: st.error(f"Errore: {e}")

# =============================================================================
# MAIN NAVIGATION
# =============================================================================
def main():
    with st.sidebar:
        st.title("🧭 Navigazione")
        sel = st.radio("", ["🏠 Monitoraggio", "🎯 Tracking ETF", "⚖️ Ottimizzazione Portafoglio", "🔬 Modelli Quantitativi", "💰 Simulazione PAC"])
    if sel == "🏠 Monitoraggio": page_dashboard()
    elif sel == "🎯 Tracking ETF": page_benchmark()
    elif sel == "⚖️ Ottimizzazione Portafoglio": page_quantitative()
    elif sel == "🔬 Modelli Quantitativi": page_models()
    else: page_pac_simulation()

if __name__ == "__main__": main()
