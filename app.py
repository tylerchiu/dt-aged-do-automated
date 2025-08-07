# order_status_automation_app.py

import streamlit as st
import pandas as pd
import xml.etree.ElementTree as ET
import paramiko
import io
import os
from zipfile import ZipFile
from dotenv import load_dotenv

# ---------- LOAD ENVIRONMENT VARIABLES ----------
load_dotenv()

# ---------- SETTINGS ----------
# Use environment variables for sensitive information
SFTP_HOST = os.getenv("SFTP_HOST")
SFTP_USER = os.getenv("SFTP_USER")
SFTP_PASS = os.getenv("SFTP_PASS")
SFTP_TARGET_PATH = os.getenv("SFTP_TARGET_PATH", "/upload")

# ---------- STREAMLIT UI ----------
st.title("Order Status Comparison & Update Tool")

st.header("Step 1: Upload Data")
dom_file = st.file_uploader("Upload Manhattan DOM/WMS data (CSV)", type="csv")
sap_file = st.file_uploader("Upload SAP export data (CSV)", type="csv")

if dom_file and sap_file:
    df_dom = pd.read_csv(dom_file)
    df_sap = pd.read_csv(sap_file)

    st.success("Files uploaded successfully!")
    
    st.header("Step 2: Compare Order Statuses")
    key_col = st.text_input("Order ID column name", value="OrderID")
    status_dom_col = st.text_input("DOM Status column name", value="Status_DOM")
    status_sap_col = st.text_input("SAP Status column name", value="Status_SAP")

    if st.button("Run Comparison"):
        merged = df_dom.merge(df_sap, on=key_col, suffixes=("_DOM", "_SAP"))
        mismatches = merged[merged[status_dom_col] != merged[status_sap_col]]
        st.dataframe(mismatches)

        st.session_state["mismatches"] = mismatches

    st.header("Step 3: Generate XML")
    if "mismatches" in st.session_state:
        mismatches = st.session_state["mismatches"]

        xml_bytes = io.BytesIO()
        root = ET.Element("Orders")
        for _, row in mismatches.iterrows():
            order = ET.SubElement(root, "Order")
            ET.SubElement(order, "OrderID").text = str(row[key_col])
            ET.SubElement(order, "NewStatus").text = row[status_sap_col]

        tree = ET.ElementTree(root)
        tree.write(xml_bytes, encoding="utf-8", xml_declaration=True)
        xml_bytes.seek(0)

        st.download_button("Download XML", data=xml_bytes, file_name="order_updates.xml")

        st.header("Step 4: Upload to SFTP")
        if st.button("Upload to SFTP"):
            try:
                ssh = paramiko.SSHClient()
                ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                ssh.connect(SFTP_HOST, username=SFTP_USER, password=SFTP_PASS)

                sftp = ssh.open_sftp()
                remote_path = os.path.join(SFTP_TARGET_PATH, "order_updates.xml")
                sftp.putfo(xml_bytes, remote_path)
                sftp.close()
                ssh.close()

                st.success("Upload successful!")
            except Exception as e:
                st.error(f"SFTP upload failed: {e}")
