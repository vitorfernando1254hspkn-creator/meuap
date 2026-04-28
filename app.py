import streamlit as st
import pandas as pd
import sqlite3
from datetime import date
from pathlib import Path
import plotly.express as px

# 1. SETUP DA PÁGINA
st.set_page_config(
    page_title="Gestão de Inadimplência",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Estilos CSS
st.markdown(
    """
    <style>
    body, .stApp {
        background-color: #F8FAFC;
    }
    section[data-testid="stSidebar"] {
        background-color: #1E3A8A;
        color: white;
    }
    section[data-testid="stSidebar"] * {
        color: white !important;
    }
    h1, h2, h3, h4, h5, h6 {
        color: #1E3A8A !important;
    }
    [data-testid="metric-container"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 10px;
        padding: 15px;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
    }
    [data-testid="metric-container"] label {
        color: #64748B !important;
        font-weight: bold;
    }
    [data-testid="metric-container"] div {
        color: #1E3A8A !important;
    }
    .stDataFrame {
        border-radius: 10px;
        overflow: hidden;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

DB_NAME = "database.db"
DB_PATH = Path(__file__).resolve().parent / DB_NAME


def get_connection():
    return sqlite3.connect(DB_PATH)


def create_tables():
    with get_connection() as conn:
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS times (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT NOT NULL,
                modalidade TEXT NOT NULL,
                status_bloqueio TEXT DEFAULT 'Não'
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS jogos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                time_id INTEGER NOT NULL,
                data_jogo DATE NOT NULL,
                rodada TEXT NOT NULL,
                valor_devido REAL DEFAULT 250.00,
                status_pagamento TEXT DEFAULT 'Pendente',
                FOREIGN KEY (time_id) REFERENCES times (id)
            )
            """
        )
        conn.commit()


def refresh_statuses():
    hoje = date.today().strftime("%Y-%m-%d")
    with get_connection() as conn:
        c = conn.cursor()
        c.execute(
            """
            UPDATE jogos
            SET status_pagamento = 'Atrasado'
            WHERE status_pagamento = 'Pendente' AND data_jogo < ?
            """,
            (hoje,),
        )
        c.execute(
            """
            UPDATE times
            SET status_bloqueio = 'Sim'
            WHERE id IN (
                SELECT time_id
                FROM jogos
                WHERE status_pagamento = 'Atrasado'
                GROUP BY time_id
                HAVING COUNT(id) > 2
            )
            """
        )
        c.execute(
            """
            UPDATE times
            SET status_bloqueio = 'Não'
            WHERE id NOT IN (
                SELECT time_id
                FROM jogos
                WHERE status_pagamento = 'Atrasado'
                GROUP BY time_id
                HAVING COUNT(id) > 2
            )
            """
        )
        conn.commit()


def seed_initial_data():
    with get_connection() as conn:
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM times")
        if c.fetchone()[0] == 0:
            times_iniciais = [
                ("Colégio A", "Vôlei Masc"),
                ("Colégio A", "Vôlei Fem"),
                ("Colégio B", "Handball Masc"),
                ("Colégio B", "Handball Fem"),
                ("Colégio C", "Futsal Masc"),
                ("Colégio C", "Basquete Masc"),
                ("Colégio D", "Futsal Masc"),
                ("Colégio D", "Vôlei Masc"),
            ]
            c.executemany("INSERT INTO times (nome, modalidade) VALUES (?, ?)", times_iniciais)

            hoje = date.today().strftime("%Y-%m-%d")
            jogos_iniciais = [
                (1, "2023-01-01", "Rodada 1", 250.00, "Atrasado"),
                (1, "2023-01-08", "Rodada 2", 250.00, "Atrasado"),
                (1, "2023-01-15", "Rodada 3", 250.00, "Atrasado"),
                (2, hoje, "Rodada 1", 250.00, "Pendente"),
                (3, "2023-01-05", "Rodada 1", 250.00, "Atrasado"),
                (4, hoje, "Rodada 2", 250.00, "Pago"),
                (5, hoje, "Rodada 2", 250.00, "Pendente"),
                (6, "2022-12-01", "Rodada 1", 250.00, "Pago"),
            ]
            c.executemany(
                "INSERT INTO jogos (time_id, data_jogo, rodada, valor_devido, status_pagamento) VALUES (?, ?, ?, ?, ?)",
                jogos_iniciais,
            )
            conn.commit()


def init_db():
    create_tables()
    seed_initial_data()
    refresh_statuses()


@st.cache_data
def run_query(query, params=()):
    with get_connection() as conn:
        return pd.read_sql_query(query, conn, params=params)


def execute_update(query, params=()):
    with get_connection() as conn:
        c = conn.cursor()
        c.execute(query, params)
        conn.commit()
        return c.rowcount


init_db()

# 3. NAVEGAÇÃO
st.sidebar.title("📊 Gestão Financeira")
menu = st.sidebar.radio("Navegação", ["Dashboard de BI", "Área de Lançamentos"])

# 4. DASHBOARD DE BI
if menu == "Dashboard de BI":
    st.title("Dashboard de Inadimplência")

    df_jogos = run_query(
        """
        SELECT j.id, j.data_jogo, j.rodada, j.valor_devido, j.status_pagamento, t.nome as time_nome, t.modalidade
        FROM jogos j
        JOIN times t ON j.time_id = t.id
        """
    )
    df_times = run_query("SELECT * FROM times")

    st.sidebar.markdown("### Filtros")
    filter_escolas = st.sidebar.multiselect(
        "Escolas",
        options=sorted(df_times['nome'].unique()) if not df_times.empty else [],
        default=sorted(df_times['nome'].unique()) if not df_times.empty else [],
    )
    filter_modalidade = st.sidebar.multiselect(
        "Modalidades",
        options=sorted(df_times['modalidade'].unique()) if not df_times.empty else [],
        default=sorted(df_times['modalidade'].unique()) if not df_times.empty else [],
    )
    filter_status = st.sidebar.multiselect(
        "Status",
        options=["Pago", "Pendente", "Atrasado"],
        default=["Pago", "Pendente", "Atrasado"],
    )

    if not df_jogos.empty:
        df_jogos = df_jogos[
            (df_jogos['time_nome'].isin(filter_escolas))
            & (df_jogos['modalidade'].isin(filter_modalidade))
            & (df_jogos['status_pagamento'].isin(filter_status))
        ]

    if df_jogos.empty:
        st.warning("Nenhum dado encontrado. Vá para a Área de Lançamentos ou ajuste os filtros.")
    else:
        total_faturado = df_jogos['valor_devido'].sum()
        total_atrasado = df_jogos[df_jogos['status_pagamento'] == 'Atrasado']['valor_devido'].sum()
        total_pendente = df_jogos[df_jogos['status_pagamento'] == 'Pendente']['valor_devido'].sum()
        total_jogos = len(df_jogos)
        indice_inadimplencia = (total_atrasado / total_faturado * 100) if total_faturado > 0 else 0
        saldo_aberto = total_atrasado + total_pendente
        ticket_medio = df_jogos['valor_devido'].mean() if total_jogos > 0 else 0

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Índice de Inadimplência", f"{indice_inadimplencia:.1f}%")
        col2.metric(
            "Saldo Total em Aberto",
            f"R$ {saldo_aberto:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        )
        col3.metric("Total de Jogos", f"{total_jogos}")
        col4.metric("Ticket Médio", f"R$ {ticket_medio:,.2f}".replace(".", ","))

        st.markdown("<br>", unsafe_allow_html=True)

        st.subheader("Visão por Time")
        col5, col6 = st.columns(2)

        df_atrasados = df_jogos[df_jogos['status_pagamento'] == 'Atrasado']
        with col5:
            if not df_atrasados.empty:
                ranking = df_atrasados.groupby(['time_nome', 'modalidade'])['valor_devido'].sum().reset_index()
                ranking['Time Completo'] = ranking['time_nome'] + " (" + ranking['modalidade'] + ")"
                ranking = ranking.sort_values(by='valor_devido', ascending=False)
                fig_ranking = px.bar(
                    ranking,
                    x='valor_devido',
                    y='Time Completo',
                    orientation='h',
                    title="Ranking de Devedores",
                    labels={'valor_devido': 'Valor em Atraso (R$)', 'Time Completo': ''},
                    color_discrete_sequence=['#1E3A8A'],
                )
                st.plotly_chart(fig_ranking, use_container_width=True)
            else:
                st.info("Nenhum devedor no momento! 🎉")

        with col6:
            if not df_atrasados.empty:
                hoje_date = pd.to_datetime(date.today().strftime("%Y-%m-%d"))
                df_atrasados_copy = df_atrasados.copy()
                df_atrasados_copy['data_jogo'] = pd.to_datetime(df_atrasados_copy['data_jogo'])
                df_atrasados_copy['dias_atraso'] = (hoje_date - df_atrasados_copy['data_jogo']).dt.days
                bins = [-1, 7, 15, 30, float('inf')]
                labels = ['1 a 7 dias', '8 a 15 dias', '16 a 30 dias', '+30 dias']
                df_atrasados_copy['faixa_atraso'] = pd.cut(df_atrasados_copy['dias_atraso'], bins=bins, labels=labels)
                aging = df_atrasados_copy.groupby('faixa_atraso', observed=False)['valor_devido'].sum().reset_index()
                aging = aging[aging['valor_devido'] > 0]
                if not aging.empty:
                    fig_aging = px.pie(
                        aging,
                        values='valor_devido',
                        names='faixa_atraso',
                        hole=0.5,
                        title="Aging (Idade da Dívida)",
                        color_discrete_sequence=px.colors.sequential.Blues_r,
                    )
                    st.plotly_chart(fig_aging, use_container_width=True)
                else:
                    st.info("Sem dados de atraso para o Aging.")
            else:
                st.info("Sem dados de atraso para o Aging.")

        st.markdown("**Status de Bloqueio**")
        df_bloqueio = df_times[['nome', 'modalidade', 'status_bloqueio']].copy()

        def highlight_bloqueio(val):
            color = '#EF4444' if val == 'Sim' else '#10B981'
            return f'color: white; background-color: {color}; font-weight: bold;'

        st.dataframe(
            df_bloqueio.style.map(highlight_bloqueio, subset=['status_bloqueio']),
            use_container_width=True,
            hide_index=True,
        )

        st.markdown("<br>", unsafe_allow_html=True)

        st.subheader("Visão Cronológica")
        col7, col8 = st.columns(2)
        with col7:
            if not df_atrasados.empty:
                inad_rodada = df_atrasados.groupby('rodada')['valor_devido'].sum().reset_index()
                fig_inad = px.bar(
                    inad_rodada,
                    x='rodada',
                    y='valor_devido',
                    title="Inadimplência por Rodada",
                    labels={'valor_devido': 'Valor Atrasado (R$)', 'rodada': 'Rodada'},
                    color_discrete_sequence=['#1E3A8A'],
                )
                st.plotly_chart(fig_inad, use_container_width=True)
            else:
                st.info("Sem inadimplência por rodada.")

        with col8:
            previsto = df_jogos.groupby('rodada')['valor_devido'].sum().reset_index()
            previsto['Tipo'] = 'Previsto'
            real = df_jogos[df_jogos['status_pagamento'] == 'Pago'].groupby('rodada')['valor_devido'].sum().reset_index()
            real['Tipo'] = 'Real'
            arrecadacao = pd.concat([previsto, real], ignore_index=True)
            fig_arrec = px.bar(
                arrecadacao,
                x='rodada',
                y='valor_devido',
                color='Tipo',
                barmode='group',
                title="Arrecadação Real vs. Prevista",
                labels={'valor_devido': 'Valor (R$)', 'rodada': 'Rodada'},
                color_discrete_sequence=['#94A3B8', '#1E3A8A'],
            )
            st.plotly_chart(fig_arrec, use_container_width=True)

elif menu == "Área de Lançamentos":
    st.title("Área de Lançamentos")

    df_times = run_query("SELECT id, nome, modalidade FROM times")
    if df_times.empty:
        st.warning("Nenhum time cadastrado no banco de dados!")

    st.subheader("Registrar Novo Jogo")
    with st.form("form_novo_jogo"):
        if not df_times.empty:
            df_times['display'] = df_times['nome'] + " - " + df_times['modalidade']
            time_dict = dict(zip(df_times['display'], df_times['id']))
            time_selecionado = st.selectbox("Selecione o Time", df_times['display'].tolist())
        else:
            time_selecionado = None

        rodada = st.selectbox(
            "Rodada",
            ["Rodada 1", "Rodada 2", "Rodada 3", "Rodada 4", "Rodada 5", "Semi-final", "Final"],
        )
        data_jogo = st.date_input("Data do Jogo")
        valor_devido = st.number_input(
            "Valor Devido (R$)",
            min_value=0.0,
            value=250.00,
            step=10.00,
            format="%.2f",
        )

        submitted = st.form_submit_button("Registrar Jogo")
        if submitted and time_selecionado:
            time_id = time_dict[time_selecionado]
            hoje_dt = date.today()
            status_inicial = 'Atrasado' if data_jogo < hoje_dt else 'Pendente'

            exist_check = run_query(
                "SELECT COUNT(*) AS count FROM jogos WHERE time_id = ? AND rodada = ?",
                (time_id, rodada),
            )
            if exist_check.iloc[0]['count'] > 0:
                st.warning("Já existe um jogo cadastrado para este time nesta rodada.")
            else:
                execute_update(
                    "INSERT INTO jogos (time_id, data_jogo, rodada, valor_devido, status_pagamento) VALUES (?, ?, ?, ?, ?)",
                    (time_id, data_jogo.strftime("%Y-%m-%d"), rodada, valor_devido, status_inicial),
                )
                refresh_statuses()
                st.success("Jogo registrado com sucesso!")
                st.rerun()

    st.markdown("<hr>", unsafe_allow_html=True)
    st.subheader("Gerenciar Jogos")

    df_jogos_edit = run_query(
        """
        SELECT j.id, t.nome as time_nome, t.modalidade, j.rodada, j.data_jogo, j.valor_devido, j.status_pagamento
        FROM jogos j
        JOIN times t ON j.time_id = t.id
        ORDER BY j.data_jogo DESC
        """
    )

    if not df_jogos_edit.empty:
        st.markdown("Altere o **Status de Pagamento** na tabela abaixo e clique em Salvar.")

        edited_df = st.data_editor(
            df_jogos_edit,
            column_config={
                "id": None,
                "time_nome": "Nome do Time",
                "modalidade": "Modalidade",
                "rodada": "Rodada",
                "data_jogo": "Data do Jogo",
                "valor_devido": st.column_config.NumberColumn(
                    "Valor Devido (R$)",
                    format="R$ %.2f",
                ),
                "status_pagamento": st.column_config.SelectboxColumn(
                    "Status de Pagamento",
                    help="Selecione o status",
                    options=["Pendente", "Pago", "Atrasado"],
                    required=True,
                ),
            },
            disabled=["time_nome", "modalidade", "rodada", "data_jogo", "valor_devido"],
            hide_index=True,
            use_container_width=True,
            key="data_editor_jogos",
        )

        if st.button("Salvar Alterações"):
            alteracoes_feitas = False
            for _, row in edited_df.iterrows():
                original_row = df_jogos_edit[df_jogos_edit['id'] == row['id']].iloc[0]
                if row['status_pagamento'] != original_row['status_pagamento']:
                    execute_update(
                        "UPDATE jogos SET status_pagamento = ? WHERE id = ?",
                        (row['status_pagamento'], int(row['id'])),
                    )
                    alteracoes_feitas = True

            if alteracoes_feitas:
                refresh_statuses()
                st.success("Status atualizado com sucesso!")
                st.rerun()
            else:
                st.info("Nenhuma alteração de status detectada.")
    else:
        st.info("Nenhum jogo registrado.")
