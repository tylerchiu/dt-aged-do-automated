import streamlit as st
import pandas as pd
import oracledb  # replaces cx_Oracle
import snowflake.connector
from dotenv import load_dotenv
import os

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

# --- HELPER FUNCTIONS ---
def get_manhattan_data():
    with oracledb.connect(**MANHATTAN_DB_CONFIG) as conn:
        df = pd.read_sql(MANHATTAN_QUERY, con=conn)
    return df

def get_vbfa_data(purchase_orders):
    placeholders = ', '.join([f"'{po}'" for po in purchase_orders])
    query = VBFA_QUERY_TEMPLATE.format(placeholders)
    conn = snowflake.connector.connect(**SAP_SNOWFLAKE_CONFIG)
    df = pd.read_sql(query, conn)
    conn.close()
    return df

def get_likp_data(delivery_numbers):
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

if st.button("Run Oracle Manhattan Query"):
    with st.spinner("Fetching Manhattan data..."):
        manhattan_df = get_manhattan_data()
        st.success(f"Retrieved {len(manhattan_df)} rows.")
        st.dataframe(manhattan_df.head())

    purchase_orders = manhattan_df['purchase order id'].drop_duplicates().tolist()
    if st.button("Fetch VBFA Data"):
        with st.spinner("Fetching VBFA delivery mappings..."):
            vbfa_df = get_vbfa_data(purchase_orders)
            st.success(f"Found {len(vbfa_df)} VBFA records.")
            st.dataframe(vbfa_df.head())

        delivery_numbers = vbfa_df['delivery_number'].drop_duplicates().tolist()
        if st.button("Fetch LIKP Statuses"):
            with st.spinner("Fetching LIKP statuses..."):
                likp_df = get_likp_data(delivery_numbers)
                st.success(f"Retrieved {len(likp_df)} LIKP records.")
                st.dataframe(likp_df.head())

            st.subheader("Merging Everything")
            merged_df = merge_all(manhattan_df, vbfa_df, likp_df)
            st.dataframe(merged_df.head())

            st.download_button("Download Full Dataset", merged_df.to_csv(index=False), file_name="merged_data.csv")

            completed_df = filter_completed(merged_df)
            st.subheader("Orders with Completed Deliveries")
            st.dataframe(completed_df)
            st.download_button("Download Completed Only", completed_df.to_csv(index=False), file_name="completed_only.csv")
