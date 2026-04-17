"""
Exercice 2 : Chargement de WikiText-2, nettoyage, insertion dans MySQL (Staging).

Usage:
    python src/load_to_staging.py \
        --db-host localhost --db-user root \
        --db-password root --db-name staging
"""
import argparse
from datasets import load_dataset
import mysql.connector
from mysql.connector import Error


def download_wikitext():
    """
    Charge le dataset WikiText-2 depuis HuggingFace.
    
    Retourne l'objet dataset contenant les splits 'train', 'validation', 'test'.
    Chaque élément possède un champ 'text'.
    """
    try:
        dataset = load_dataset("Salesforce/wikitext", "wikitext-2-raw-v1")
        return dataset
    except Exception as e:
        print(f"Erreur lors du chargement depuis Hugging Face : {e}")
        return None


def clean_split(dataset_split):
    """
    Nettoie un split du dataset.
    
    Args:
        dataset_split: un split HuggingFace (ex: dataset["train"])
    
    Returns:
        Liste de chaînes de caractères nettoyées.
    """
    #   1. Extraire la liste des textes depuis dataset_split (champ "text")
    #   2. Supprimer les lignes vides ou ne contenant que des espaces
    #      Indice : utiliser str.strip() pour vérifier
    #   3. Supprimer les doublons
    #      Indice : convertir en set ou utiliser pandas.DataFrame.drop_duplicates()
    #   4. Retourner la liste nettoyée
    texts = [t.strip() for t in dataset_split["text"]]
    texts = list( dict.fromkeys(texts) )
    return texts


def create_mysql_connection(host, user, password, database):
    """
    Crée et retourne une connexion MySQL.
    Retourne None en cas d'erreur.
    """

    mydb = mysql.connector.connect(
    host=host,
    user=user,
    password=password,
    database=database
    )
    return mydb


def create_table(connection):
    """
    Crée la table 'texts' dans la base staging si elle n'existe pas.
    
    Schéma attendu :
        id          INT AUTO_INCREMENT PRIMARY KEY
        text        TEXT NOT NULL
        split       VARCHAR(20) NOT NULL
        created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    """
    cursor = connection.cursor()
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS texts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            text TEXT NOT NULL,
            split VARCHAR(20) NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    connection.commit()
    cursor.close()


def insert_data(connection, texts, split_name):
    """
    Insère les textes nettoyés dans la table 'texts'.
    
    Args:
        connection: connexion MySQL active
        texts: liste de chaînes de caractères
        split_name: nom du split ("train", "validation", "test")
    """
    #   1. Créer un curseur
    #   2. Préparer la requête INSERT INTO texts (text, split) VALUES (%s, %s)
    #   3. Préparer les valeurs : liste de tuples (text, split_name)
    #   4. Utiliser cursor.executemany() pour l'insertion par batch
    #   5. Commit et afficher le nombre de lignes insérées
    print(split_name)
    cursor = connection.cursor()
    insert_query = (
        """
        INSERT INTO texts (text, split)
        VALUES (%s, %s); 
        """
    )
    values = [(t, split_name) for t in texts]
    cursor.executemany(insert_query, values)
    connection.commit()



def validate_data(connection):
    """
    Valide les données insérées en exécutant des requêtes SQL.
    
    Requêtes à exécuter :
        1. Nombre de lignes par split (GROUP BY)
        2. Nombre de textes vides (WHERE TRIM(text) = '')
        3. Aperçu des 5 premières lignes (id, début du texte, split)
    """
    # Exécuter chaque requête, récupérer les résultats avec fetchall(),
    #   et les afficher de manière lisible.
    cursor = connection.cursor()
    cursor.execute(
        """
        SELECT split, COUNT(*) as number_of_rows
        FROM texts
        GROUP BY split
        ORDER BY split
        """
    )
    rows = cursor.fetchall()
    print("Nombre de lignes par split :")
    for row in rows:
        print(f"  {row[0]}: {row[1]}")

    cursor.execute(
        """
        SELECT COUNT(*) 
        FROM texts
        WHERE TRIM(text) = ''
        """
    )
    rows = cursor.fetchall()
    print(f"\nNombre de textes vides : {rows[0][0]}")

    cursor.execute(
        """
        SELECT id, LEFT(text, 50) as text_start, split
        FROM texts
        ORDER BY id
        LIMIT 5
        """
    )
    rows = cursor.fetchall()
    print("\nAperçu des 5 premières lignes :")
    for row in rows:
        print(f"  id: {row[0]}, split: {row[2]}, text start: '{row[1]}'")

    cursor.close()
    


def main():
    parser = argparse.ArgumentParser(
        description="Charge WikiText-2 dans MySQL (zone Staging)"
    )
    parser.add_argument("--db-host", type=str, default="localhost")
    parser.add_argument("--db-user", type=str, default="root")
    parser.add_argument("--db-password", type=str, default="root")
    parser.add_argument("--db-name", type=str, default="staging")
    args = parser.parse_args()

    # 1. Charger le dataset
    print("Chargement du dataset WikiText-2...")
    dataset = download_wikitext()
    if dataset is None:
        print("Erreur lors du chargement du dataset.")
        return

    # 2. Connexion MySQL
    print("Connexion à MySQL...")
    connection = create_mysql_connection(
        args.db_host, args.db_user, args.db_password, args.db_name 
    )
    if connection is None:
        return

    # 3. Créer la table
    print("Création de la table...")
    create_table(connection)

    # 4. Nettoyer et insérer chaque split
    for split_name in ["train", "validation", "test"]:
        print(f"\nTraitement du split '{split_name}'...")
        print(f"  {len(dataset[split_name])} lignes avant nettoyage")
        cleaned = clean_split(dataset[split_name])
        print(f"  {len(cleaned)} lignes après nettoyage")
        insert_data(connection, cleaned, split_name)

    # 5. Validation
    print("\n--- Validation des données ---")
    validate_data(connection)

    # 6. Fermeture
    connection.close()
    print("\nTerminé.")


if __name__ == "__main__":
    main()