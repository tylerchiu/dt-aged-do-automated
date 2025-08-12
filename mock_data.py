import pandas as pd

def get_mock_manhattan_data():
    return pd.DataFrame({
        'purchase order id': ['700386137', '700386137', '700796884', '700999000', '700999001'],
        'po line id': ['10', '20', '10', '10', '20'],
        'do': ['DOP0069106132'] * 5,
        'qty': [2, 1, 1, 3, 5],
        'item': ['31100001', '31060001', '60217546', '60217546', '60217546'],
        'facility': ['1000'] * 5,
        'a status': ['35'] * 5,
        'do status': ['130'] * 5,
        'do dtl status': ['130'] * 5,
        'po status': ['600'] * 5,
        'created': ['3/6/2025'] * 5,
        'last updated': ['7/26/2025'] * 5
    })

def get_mock_vbfa_data():
    return pd.DataFrame({
        'preceding_doc': ['700386137', '700386137', '700796884', '700999000', '700999001'],
        'preceding_item': ['10', '20', '10', '10', '20'],
        'delivery_number': ['8065797046', '8065797046', '8065797049', '8065797050', '8065797051']
    })

def get_mock_likp_data():
    return pd.DataFrame({
        'delivery_number': ['8065797046', '8065797049', '8065797050', '8065797051'],
        'delivery_status': ['C', 'A', 'C', 'C']
    })

def load_mock_csv(filename):
    try:
        return pd.read_csv(filename)
    except FileNotFoundError:
        st.warning(f"Mock CSV file '{filename}' not found. Please upload it or turn off CSV mode.")
        return pd.DataFrame()
    except Exception as e:
        st.error(f"Error loading mock CSV '{filename}': {e}")
        return pd.DataFrame()

