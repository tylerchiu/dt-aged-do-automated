import streamlit as st
import pandas as pd
import oracledb
import snowflake.connector
from dotenv import load_dotenv
import os
from mock_data import get_mock_manhattan_data, get_mock_vbfa_data, get_mock_likp_data, load_mock_csv

# Load environment variables
load_dotenv()

# --- CONFIGURATION ---
MANHATTAN_DB_CONFIG = {
    'user': os.getenv('ORACLE_USER'),
    'password': os.getenv('ORACLE_PASSWORD'),
    'dsn': os.getenv('ORACLE_DSN')
}

SAP_SNOWFLAKE_CONFIG = {
    'user': os.getenv('SNOWFLAKE_USER'),
    'password': os.getenv('SNOWFLAKE_PASSWORD'),
    'account': os.getenv('SNOWFLAKE_ACCOUNT'),
    'warehouse': os.getenv('SNOWFLAKE_WAREHOUSE'),
    'database': os.getenv('SNOWFLAKE_DATABASE'),
    'schema': os.getenv('SNOWFLAKE_SCHEMA')
}

# --- QUERY STRINGS ---
MANHATTAN_QUERY = """
-- Your full Oracle Manhattan query goes here
SELECT * FROM YOUR_MANHATTAN_VIEW_OR_QUERY
"""

VBFA_QUERY_TEMPLATE = """
SELECT VBELV AS preceding_doc, POSNV AS preceding_item, VBELN AS delivery_number
FROM VBFA
WHERE VBELV IN ({})
AND VBTYP_N = 'J'
"""

LIKP_QUERY_TEMPLATE = """
SELECT VBELN AS delivery_number, GBSTK AS delivery_status
FROM LIKP
WHERE VBELN IN ({})
"""

# --- MOCK MODE ---
USE_MOCK_DATA = st.sidebar.checkbox("Use mock data", value=True)
USE_MOCK_CSV = st.sidebar.checkbox("Load mock data from CSVs (if uploaded)", value=False)
STEP_THROUGH = st.sidebar.checkbox("Step through queries (preview each stage)", value=False)

if st.sidebar.button("🔄 Reset"):
    for key in st.session_state.keys():
        del st.session_state[key]
    st.experimental_rerun()

# --- HELPER FUNCTIONS ---
def get_manhattan_data():
    if USE_MOCK_DATA:
        return load_mock_csv("mock_manhattan.csv") if USE_MOCK_CSV else get_mock_manhattan_data()
    else:
        with oracledb.connect(**MANHATTAN_DB_CONFIG) as conn:
            return pd.read_sql(MANHATTAN_QUERY, con=conn)

def get_vbfa_data(purchase_orders):
    if USE_MOCK_DATA:
        return load_mock_csv("mock_vbfa.csv") if USE_MOCK_CSV else get_mock_vbfa_data()
    else:
        placeholders = ', '.join([f"'{po}'" for po in purchase_orders])
        query = VBFA_QUERY_TEMPLATE.format(placeholders)
        conn = snowflake.connector.connect(**SAP_SNOWFLAKE_CONFIG)
        df = pd.read_sql(query, conn)
        conn.close()
        return df

def get_likp_data(delivery_numbers):
    if USE_MOCK_DATA:
        return load_mock_csv("mock_likp.csv") if USE_MOCK_CSV else get_mock_likp_data()
    else:
        placeholders = ', '.join([f"'{d}'" for d in delivery_numbers])
        query = LIKP_QUERY_TEMPLATE.format(placeholders)
        conn = snowflake.connector.connect(**SAP_SNOWFLAKE_CONFIG)
        df = pd.read_sql(query, conn)
        conn.close()
        return df

def merge_all(manhattan_df, vbfa_df, likp_df):
    manhattan_df['Order_Line'] = manhattan_df['purchase order id'].astype(str) + '-' + manhattan_df['po line id'].astype(str)
    vbfa_df['Order_Line'] = vbfa_df['preceding_doc'].astype(str) + '-' + vbfa_df['preceding_item'].astype(str)
    merged = manhattan_df.merge(vbfa_df[['Order_Line', 'delivery_number']], on='Order_Line', how='left')
    final = merged.merge(likp_df, on='delivery_number', how='left')
    return final

def filter_completed(df):
    return df[df['delivery_status'] == 'C']

# --- STREAMLIT APP UI ---
st.title("Aged Orders & SAP Delivery Checker")

if not STEP_THROUGH:
    if st.button("Run Full Pipeline"):
        manhattan_df = get_manhattan_data()
        vbfa_df = get_vbfa_data(manhattan_df['purchase order id'].drop_duplicates().tolist())
        likp_df = get_likp_data(vbfa_df['delivery_number'].drop_duplicates().tolist())

        merged_df = merge_all(manhattan_df, vbfa_df, likp_df)
        completed_df = filter_completed(merged_df)

        st.subheader("Merged Full Dataset")
        st.dataframe(merged_df.head())
        st.download_button("Download Full Dataset", merged_df.to_csv(index=False), file_name="merged_data.csv")

        st.subheader("Orders with Completed Deliveries")
        st.dataframe(completed_df)
        st.download_button("Download Completed Only", completed_df.to_csv(index=False), file_name="completed_only.csv")

else:
    if st.button("Run Oracle Manhattan Query"):
        manhattan_df = get_manhattan_data()
        st.session_state.manhattan_df = manhattan_df
        st.success(f"Retrieved {len(manhattan_df)} rows.")
        st.dataframe(manhattan_df.head())

    if "manhattan_df" in st.session_state:
        manhattan_df = st.session_state.manhattan_df
        purchase_orders = manhattan_df['purchase order id'].drop_duplicates().tolist()

        if st.button("Fetch VBFA Data"):
            vbfa_df = get_vbfa_data(purchase_orders)
            st.session_state.vbfa_df = vbfa_df
            st.success(f"Found {len(vbfa_df)} VBFA records.")
            st.dataframe(vbfa_df.head())

    if "vbfa_df" in st.session_state and "manhattan_df" in st.session_state:
        vbfa_df = st.session_state.vbfa_df
        manhattan_df = st.session_state.manhattan_df
        delivery_numbers = vbfa_df['delivery_number'].drop_duplicates().tolist()

        if st.button("Fetch LIKP Statuses"):
            likp_df = get_likp_data(delivery_numbers)
            st.session_state.likp_df = likp_df
            st.success(f"Retrieved {len(likp_df)} LIKP records.")
            st.dataframe(likp_df.head())

    if all(k in st.session_state for k in ["manhattan_df", "vbfa_df", "likp_df"]):
        st.subheader("Merging Everything")
        merged_df = merge_all(
            st.session_state.manhattan_df,
            st.session_state.vbfa_df,
            st.session_state.likp_df
        )
        st.session_state.merged_df = merged_df
        st.dataframe(merged_df.head())

        st.download_button("Download Full Dataset", merged_df.to_csv(index=False), file_name="merged_data.csv")

        completed_df = filter_completed(merged_df)
        st.subheader("Orders with Completed Deliveries")
        st.dataframe(completed_df)
        st.download_button("Download Completed Only", completed_df.to_csv(index=False), file_name="completed_only.csv")
