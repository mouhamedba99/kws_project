import pandas as pd
from sqlalchemy import create_engine, text 
from datetime import datetime

# ================================
# 1️⃣ Paramètres de connexion MySQL
# ================================
user = "root"
password = ""
host = "localhost"
database = "kws_dw"

engine = create_engine(f"mysql+pymysql://{user}:{password}@{host}/{database}")

# ================================
# 2️⃣ Charger le fichier Excel source
# ================================
# ❗ CORRECTION 2 : Utilisation d'une chaîne brute (r"...") pour éviter le SyntaxError
file_path = r"C:\Users\user\Desktop\M2BI\kws_project\data\macrobus.xlsx"

# Liste des feuilles (onglets Excel)
sheets = pd.ExcelFile(file_path).sheet_names
print("Feuilles trouvées :", sheets)

# Exemple : chargement d'une feuille 'customers'
customers = pd.read_excel(file_path, sheet_name='customers')

# ================================
# 3️⃣ Nettoyer les données de base
# ================================
customers = customers.rename(columns=lambda x: x.strip())
customers['record_source'] = 'macrobus_excel'
customers['load_date'] = datetime.now()

# ================================
# 4️⃣ Charger dans le Hub correspondant
# ================================

# Requêtes préparées pour les insertions (meilleure pratique et sécurité)
INSERT_HUB_STMT = text("""
    INSERT INTO hub_customer (customer_key, record_source, load_date)
    VALUES (:customer_key, :record_source, NOW())
""")

INSERT_SAT_STMT = text("""
    INSERT INTO sat_customer_detail (hub_customer_id, customer_name, phone, country, record_source, load_date)
    VALUES (:hub_id, :name, :phone, :country, :record_source, NOW())
""")

# ❗ CORRECTION 3 : Utilisation de connection.execute() dans une transaction
with engine.connect() as connection:
    trans = connection.begin()
    try:
        for index, row in customers.iterrows():
            key = str(row['customerNumber'])
            name = row.get('customerName', '')
            phone = row.get('phone', '')
            country = row.get('country', '')
            
            # Vérifie si le client existe déjà
            # Le pd.read_sql peut rester avec l'engine
            check_query = f"SELECT hub_customer_id FROM hub_customer WHERE customer_key='{key}'"
            existing = pd.read_sql(check_query, engine)
            
            if existing.empty:
                # Insère dans le hub_customer en utilisant la paramétrisation
                connection.execute(
                    INSERT_HUB_STMT,
                    {'customer_key': key, 'record_source': 'macrobus_excel'}
                )
                
                # Récupérer l'ID nouvellement inséré
                hub_id = pd.read_sql(f"SELECT hub_customer_id FROM hub_customer WHERE customer_key='{key}'", engine).iloc[0,0]
                
                # Insère dans le satellite en utilisant la paramétrisation
                connection.execute(
                    INSERT_SAT_STMT,
                    {
                        'hub_id': hub_id, 
                        'name': name, 
                        'phone': phone, 
                        'country': country, 
                        'record_source': 'macrobus_excel'
                    }
                )
            else:
                print(f"Client {key} déjà existant, ignoré.")
        
        trans.commit()
        print("✅ Données clients chargées avec succès !")
    except Exception as e:
        # ❗ En cas d'erreur, annule la transaction
        trans.rollback()
        print(f"❌ Échec du chargement des données. Transaction annulée. Erreur : {e}")