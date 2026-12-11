#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_dataset.py — SmartSupply AI / Sprint 1 · G5
====================================================

Génère le jeu de données synthétique de la société pédagogique
**Atlas Distribution Logistics** (Maroc) à partir du dictionnaire de données
`docs/SmartSupply_AI_Dictionnaire_de_donnees_1.pdf` et du diagramme de classes
`docs/Diagramme_de_classe_smartSupply_AI.drawio`.

Sorties :
    output/csv/<Table>.csv       31 tables (UTF-8)
    output/sql/seed.sql          DDL + INSERT (PostgreSQL 14+ / Snowflake)
    output/pdfs/*.pdf            40 documents du scénario 4 (RAG)
    docs/witness_scenarios.json  UUID exacts des 4 scénarios témoins

Déterminisme : toutes les valeurs dérivent de config.json -> seed (42) et
reference_date. Les UUID sont déterministes (uuid5) : deux exécutions
produisent des fichiers identiques.

Données 100 % fictives : aucun nom, CIN, plaque, adresse, e-mail ou coordonnée
bancaire réelle. Domaine de messagerie de test RFC 2606 (.example).
"""

from __future__ import annotations

import json
import re
import shutil
import time
import unicodedata
import uuid
from pathlib import Path
from xml.sax.saxutils import escape as xesc

import numpy as np
import pandas as pd
from faker import Faker
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

# ---------------------------------------------------------------------------
# 0. Configuration, chemins, horloge de référence
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))

SEED = int(CFG["seed"])
HISTORY = int(CFG["history_days"])
REF = pd.Timestamp(CFG["reference_date"] + " 09:00:00")
BASE = REF.normalize()

CSV_DIR = ROOT / CFG["paths"]["csv"]
SQL_DIR = ROOT / CFG["paths"]["sql"]
PDF_DIR = ROOT / CFG["paths"]["pdfs"]
DOCS_DIR = ROOT / CFG["paths"]["docs"]

RNG = np.random.default_rng(SEED)
FAKE = Faker("fr_FR")
Faker.seed(SEED)

V = CFG["volumes"]
WHS = CFG["warehouses"]
ROLES = CFG["roles"]

NS = uuid.UUID("6f1c2a48-3b7d-4c2e-9a51-8d0e7b6c5f41")


def uid(table: str, i: int) -> str:
    """UUID déterministe (uuid5) pour la ligne i de la table donnée."""
    return str(uuid.uuid5(NS, f"{table}:{i}"))


def uids(table: str, n: int) -> list[str]:
    return [uid(table, i) for i in range(1, n + 1)]


def slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = "".join(c for c in value if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", value.lower())


# ---------------------------------------------------------------------------
# 1. Schéma relationnel déduit du dictionnaire de données (31 tables)
# ---------------------------------------------------------------------------
def C(name, sqltype, nullable=False, pk=False, fk=None, unique=False):
    return {
        "name": name,
        "type": sqltype,
        "nullable": nullable,
        "pk": pk,
        "fk": fk,
        "unique": unique,
    }


U = "VARCHAR(36)"  # UUID stocké en texte : portable PostgreSQL / Snowflake
SCHEMA = [
    ("Role", [
        C("id_role", "INTEGER", pk=True),
        C("NomRole", "VARCHAR(80)"),
        C("DescriptionRole", "VARCHAR(400)", nullable=True),
        C("DateCreation", "DATE"),
    ]),
    ("Utilisateur", [
        C("utilisateurID", U, pk=True),
        C("nom", "VARCHAR(80)"),
        C("prenom", "VARCHAR(80)"),
        C("email", "VARCHAR(160)"),
        C("CIN", "VARCHAR(30)"),
        C("Adresse", "VARCHAR(255)"),
        C("derniereConnexion", "TIMESTAMP"),
        C("actif", "BOOLEAN"),
        C("motDePasse", "VARCHAR(120)"),
        C("mise_a_jour", "TIMESTAMP"),
        C("id_role", "INTEGER", fk=("Role", "id_role")),
    ]),
]

# Tables d'héritage : la PK est aussi FK vers Utilisateur (1..1)
for _sub in ["Administrateur", "Directeur", "ResponsableLogistique",
             "ResponsableFinancier", "ResponsableStocks", "ResponsableAchats",
             "ResponsableCommercial"]:
    SCHEMA.append((_sub, [
        C("utilisateurID", U, pk=True, fk=("Utilisateur", "utilisateurID")),
    ]))

SCHEMA += [
    ("categorieProduit", [
        C("idCategorie", U, pk=True),
        C("nom", "VARCHAR(80)"),
    ]),
    ("Produit", [
        C("idProduit", U, pk=True),
        C("reference", "VARCHAR(30)"),
        C("libelle", "VARCHAR(160)"),
        C("prixUnitaire", "NUMERIC(12,2)"),
        C("poids", "NUMERIC(10,3)"),
        C("volume", "NUMERIC(10,4)"),
        C("unite", "VARCHAR(20)"),
        C("actif", "BOOLEAN"),
        C("idCategorie", U, fk=("categorieProduit", "idCategorie")),
    ]),
    ("client", [
        C("idClient", U, pk=True),
        C("nom", "VARCHAR(160)"),
        C("adresse", "VARCHAR(255)", nullable=True),
        C("segment", "VARCHAR(30)", nullable=True),
        C("actif", "BOOLEAN"),
        C("idResponsableCommercial", U, fk=("ResponsableCommercial", "utilisateurID")),
    ]),
    ("CommandeClient", [
        C("idCommande", U, pk=True),
        C("dateCommande", "TIMESTAMP"),
        C("statut", "VARCHAR(30)"),
        C("adresseLivraison", "VARCHAR(255)"),
        C("idClient", U, fk=("client", "idClient")),
        C("idResponsableCommercial", U, fk=("ResponsableCommercial", "utilisateurID")),
    ]),
    # quantite / prixUnitaire : extension documentée (méthodes ajouterLigne /
    # calculerMontant du diagramme) ; absents de la fiche du dictionnaire.
    ("LigneCommandeClient", [
        C("idLigneClient", U, pk=True),
        C("quantite", "NUMERIC(10,2)"),
        C("prixUnitaire", "NUMERIC(12,2)"),
        C("idCommande", U, fk=("CommandeClient", "idCommande")),
        C("idProduit", U, fk=("Produit", "idProduit")),
    ]),
    ("Entrepot", [
        C("idEntrepot", U, pk=True),
        C("nom", "VARCHAR(120)"),
        C("adresse", "VARCHAR(255)"),
        C("capacite", "NUMERIC(12,2)"),
        C("uniteCapacite", "VARCHAR(20)"),
        C("actif", "BOOLEAN"),
    ]),
    ("Stock", [
        C("idStock", U, pk=True),
        C("quantitePhysique", "NUMERIC(12,2)"),
        C("derniereMaj", "TIMESTAMP"),
        C("version", "INTEGER"),
        C("idProduit", U, fk=("Produit", "idProduit")),
        C("idEntrepot", U, fk=("Entrepot", "idEntrepot")),
    ]),
    ("MouvementStock", [
        C("idMvmStock", U, pk=True),
        C("type", "VARCHAR(20)"),
        C("quantite", "NUMERIC(12,2)"),
        C("dateMouvement", "TIMESTAMP"),
        C("referenceOperation", "VARCHAR(60)", nullable=True),
        C("idStock", U, fk=("Stock", "idStock")),
        C("idResponsableStocks", U, fk=("ResponsableStocks", "utilisateurID")),
    ]),
    ("vehicule", [
        C("idVehicule", U, pk=True),
        C("immatriculation", "VARCHAR(20)"),
        C("capacitePoids", "NUMERIC(10,2)"),
        C("capaciteVolume", "NUMERIC(10,2)"),
        C("coutParKm", "NUMERIC(6,2)"),
        C("disponible", "BOOLEAN"),
    ]),
    ("Expedition", [
        C("idExpedition", U, pk=True),
        C("dateCreation", "TIMESTAMP"),
        C("adresseDepart", "VARCHAR(255)"),
        C("idCommande", U, fk=("CommandeClient", "idCommande")),
        C("idEntrepot", U, fk=("Entrepot", "idEntrepot")),
        C("idResponsableLogistique", U, fk=("ResponsableLogistique", "utilisateurID")),
    ]),
    ("Livraison", [
        C("idLivraison", U, pk=True),
        C("datePrevue", "TIMESTAMP", nullable=True),
        C("dateReelle", "TIMESTAMP", nullable=True),
        C("statut", "VARCHAR(30)"),
        C("adresseLivraison", "VARCHAR(255)"),
        C("idExpedition", U, fk=("Expedition", "idExpedition")),
        C("idVehicule", U, nullable=True, fk=("vehicule", "idVehicule")),
        C("idResponsableLogistique", U, nullable=True,
          fk=("ResponsableLogistique", "utilisateurID")),
    ]),
    ("evenementLivraison", [
        C("idevenement", U, pk=True),
        C("ancienStatut", "VARCHAR(30)", nullable=True),
        C("nouveauStatut", "VARCHAR(30)"),
        C("date", "TIMESTAMP"),
        C("idLivraison", U, fk=("Livraison", "idLivraison")),
        C("idResponsableLogistique", U, fk=("ResponsableLogistique", "utilisateurID")),
    ]),
    ("Facture", [
        C("idFacture", U, pk=True),
        C("date", "DATE"),
        C("montant", "NUMERIC(14,2)"),
        C("referenceSimulation", "VARCHAR(60)", nullable=True),
        C("idFournisseur", U, nullable=True, fk=("Fournisseur", "idFournisseur")),
        C("idClient", U, nullable=True, fk=("client", "idClient")),
        C("idCommande", U, nullable=True, fk=("CommandeClient", "idCommande")),
        C("idCmdFournisseur", U, nullable=True,
          fk=("commandeFournisseur", "idCmdFournisseur")),
        C("idResponsableFinancier", U, fk=("ResponsableFinancier", "utilisateurID")),
    ]),
    ("PaiementSimule", [
        C("idPaiementSI", U, pk=True),
        C("date", "DATE"),
        C("montant", "NUMERIC(14,2)"),
        C("referencceSimulation", "VARCHAR(60)"),
        C("idFacture", U, fk=("Facture", "idFacture")),
        # UNIQUE : un ResponsableFinancier ne porte qu'un seul paiement simulé.
        C("idResponsableFinancier", U, unique=True,
          fk=("ResponsableFinancier", "utilisateurID")),
    ]),
    ("DocumentPDF", [
        C("id", U, pk=True),
        C("titre", "VARCHAR(200)"),
        C("emplacement", "VARCHAR(255)"),
        C("origine", "VARCHAR(60)", nullable=True),
        C("version", "VARCHAR(20)"),
        C("statutIndexation", "VARCHAR(20)"),
        C("dateAjout", "TIMESTAMP"),
        C("dateIndexation", "TIMESTAMP", nullable=True),
    ]),
    ("PassageDocument", [
        C("idPassage", U, pk=True),
        C("numeroPage", "INTEGER"),
        C("section", "VARCHAR(120)", nullable=True),
        C("ordre", "INTEGER"),
        C("texte", "TEXT"),
        C("idDocumentPDF", U, fk=("DocumentPDF", "id")),
    ]),
    ("questionDocumentaire", [
        C("idQuestion", U, pk=True),
        C("text", "TEXT"),
        C("date", "TIMESTAMP"),
        C("utilisateurID", U, fk=("Utilisateur", "utilisateurID")),
    ]),
    ("reponseRAG", [
        C("idReponse", U, pk=True),
        C("text", "TEXT"),
        C("informationSuffisante", "BOOLEAN"),
        C("dateCreation", "TIMESTAMP"),
        C("idQuestion", U, fk=("questionDocumentaire", "idQuestion")),
    ]),
    ("Citation", [
        C("idCitation", U, pk=True),
        C("page", "INTEGER"),
        C("section", "VARCHAR(120)", nullable=True),
        C("idReponse", U, fk=("reponseRAG", "idReponse")),
        C("idPassage", U, fk=("PassageDocument", "idPassage")),
    ]),
    ("Fournisseur", [
        C("idFournisseur", U, pk=True),
        C("nom", "VARCHAR(160)"),
        C("adresse", "VARCHAR(255)"),
        C("delaiApprovisionnementJours", "INTEGER"),
        C("conditionsPaiement", "VARCHAR(120)", nullable=True),
        C("fiabiliteSimulee", "NUMERIC(5,2)", nullable=True),
        C("idResponsableAchats", U, fk=("ResponsableAchats", "utilisateurID")),
    ]),
    ("commandeFournisseur", [
        C("idCmdFournisseur", U, pk=True),
        C("dateCommande", "TIMESTAMP"),
        C("dateReceptionPrevue", "DATE", nullable=True),
        C("statut", "VARCHAR(30)"),
        C("adresseReception", "VARCHAR(255)"),
        C("idFournisseur", U, fk=("Fournisseur", "idFournisseur")),
        C("idResponsableAchats", U, fk=("ResponsableAchats", "utilisateurID")),
    ]),
    ("ligneCommandeFournisseur", [
        C("idLigneCMD", U, pk=True),
        C("quantite", "NUMERIC(10,2)"),
        C("prixAchatUnitaire", "NUMERIC(12,2)"),
        C("idCmdFournisseur", U, fk=("commandeFournisseur", "idCmdFournisseur")),
        C("idProduit", U, fk=("Produit", "idProduit")),
    ]),
]

COLUMNS = {t: [c["name"] for c in cols] for t, cols in SCHEMA}
DATA: dict[str, dict[str, list]] = {}


def put(table: str, **cols):
    expected = set(COLUMNS[table])
    given = set(cols)
    if expected != given:
        raise ValueError(f"{table}: colonnes manquantes {expected - given} "
                         f"/ inconnues {given - expected}")
    DATA[table] = {k: list(v) for k, v in cols.items()}


# ---------------------------------------------------------------------------
# 2. Utilitaires de génération
# ---------------------------------------------------------------------------
def dt_series(dmin: int, dmax: int, n: int, hmin: int = 8, hmax: int = 19):
    """n horodatages entre il y a dmax et dmin jours (heures ouvrées)."""
    d = RNG.integers(dmin, dmax + 1, n)
    s = RNG.integers(hmin * 3600, hmax * 3600, n)
    return BASE - pd.to_timedelta(d, unit="D") + pd.to_timedelta(s, unit="s")


def date_series(dmin: int, dmax: int, n: int):
    d = RNG.integers(dmin, dmax + 1, n)
    return BASE - pd.to_timedelta(d, unit="D")


def fmt(idx) -> list[str]:
    return pd.DatetimeIndex(idx).strftime("%Y-%m-%d %H:%M:%S").tolist()


def fmt_d(idx) -> list[str]:
    return pd.DatetimeIndex(idx).strftime("%Y-%m-%d").tolist()


def s_dt(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%d %H:%M:%S")


def s_d(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%d")


META: dict = {}

PRENOMS = ["Youssef", "Salma", "Karim", "Imane", "Mehdi", "Soukaina", "Ayoub",
           "Hind", "Bilal", "Amina", "Rachid", "Fatima", "Omar", "Sara", "Anas",
           "Meryem", "Khalid", "Loubna", "Zakaria", "Ilham", "Yassine", "Asmae",
           "Reda", "Chaimae", "Tarik", "Naima", "Amine", "Hajar", "Adil",
           "Ghizlane", "Marouane", "Rim", "Said", "Sanaa", "Hicham", "Kenza",
           "Abdellah", "Douaa", "Ilyas", "Salima", "Kamal", "Wafaa", "Badr",
           "Ikram", "Nabil", "Zineb", "Mourad", "Hafida", "Younes", "Naoual",
           "Ismail", "Ghita", "Aziz", "Souad", "Driss", "Khaoula", "Hamza",
           "Nadia", "Simo", "Oumaima"]

NOMS = ["El Amrani", "Bennani", "Alaoui", "Cherkaoui", "Bennis", "Tazi",
        "El Fassi", "Berrada", "Zniber", "Lahlou", "Sekkat", "Kettani",
        "Bouazza", "Ouazzani", "Rami", "Sbai", "El Idrissi", "Moutawakil",
        "Daoudi", "Bakkali", "Chraibi", "El Khattabi", "Naciri", "Mansouri",
        "Hajji", "Benslimane", "Errahmani", "Chafik", "Bouhaddou", "Lamrani",
        "Ziani", "Mekouar", "Benjelloun", "Sefrioui", "Belghiti", "Hassouni",
        "Kabbaj", "Bouhlal", "Guerraoui", "Lazrak", "Ait Taleb", "Ouali",
        "Fadili", "Benali", "Zeroual", "Sqalli", "Boukhris", "Belkadi"]

VILLES = ["Casablanca", "Rabat", "Tanger", "Marrakech", "Fès", "Salé",
          "Agadir", "Meknès", "Oujda", "Kénitra", "Tétouan", "Safi",
          "El Jadida", "Béni Mellal", "Nador"]
VILLES_P = [0.35, 0.10, 0.09, 0.08, 0.07, 0.06, 0.05, 0.04, 0.03, 0.03,
            0.02, 0.02, 0.02, 0.02, 0.02]

VOIES = ["Rue", "Avenue", "Boulevard", "Allée", "Lot", "Résidence"]
VOIES_NOMS = ["Al Massira", "Hassan II", "Mohammed V", "Des Orangers",
              "Ibn Sina", "Al Qods", "Zerktouni", "Anfa", "Al Amal",
              "Des Écoles", "Oued Sebou", "Moulay Ismail", "Al Boustane",
              "Ibn Battouta", "Des Palmiers"]
QUARTIERS = ["Maârif", "Gauthier", "Sidi Maârouf", "Hay Hassani", "Aïn Sebaâ",
             "Bourgogne", "Racine", "Beausejour", "Oulfa", "Bettana",
             "Tabriquet", "Sidi Ghanem", "Guéliz", "Médina", "Narjiss"]

MARQUES = ["AtlasPro", "MedinaTech", "NovaSupply", "SaharaLine", "CedarHome",
           "AnfaWear", "ZelligeFood", "TangerTools", "KasbahPrint",
           "MaghrebPack"]

ACTIVITES = ["Négoce", "Distribution", "Commerce", "Grossiste", "Épicerie",
             "Pharmacie", "Quincaillerie", "Boulangerie", "Pâtisserie",
             "Restauration", "Hôtellerie", "Garage", "Menuiserie",
             "Électricité", "Plomberie", "Boutique", "Supérette", "Café",
             "Textile", "Informatique"]
FORMES = ["SARL", "SARL AU", "SA", "SNC", "Auto-entrepreneur"]


def adresse(ville: str) -> str:
    return (f"{int(RNG.integers(1, 480))} {VOIES[int(RNG.integers(0, len(VOIES)))]} "
            f"{VOIES_NOMS[int(RNG.integers(0, len(VOIES_NOMS)))]}, "
            f"quartier {QUARTIERS[int(RNG.integers(0, len(QUARTIERS)))]}, {ville}")


# ---------------------------------------------------------------------------
# 3. Référentiels : rôles, utilisateurs, produits, clients, entrepôts
# ---------------------------------------------------------------------------
def gen_references():
    """Role + Utilisateur + les 7 tables d'héritage."""
    n_role = V["Role"]
    put("Role",
        id_role=list(range(1, n_role + 1)),
        NomRole=[r["NomRole"] for r in ROLES],
        DescriptionRole=[r["DescriptionRole"] for r in ROLES],
        DateCreation=fmt_d(date_series(380, 430, n_role)))

    n = V["Utilisateur"]
    role_ids = []
    for r in ROLES:
        role_ids += [r["id_role"]] * V[r["NomRole"].replace(" ", "")]
    if len(role_ids) != n:
        raise ValueError("Répartition des rôles incohérente avec le volume Utilisateur")
    role_ids = np.array(role_ids)

    prenoms = np.array(PRENOMS)[RNG.choice(len(PRENOMS), n, replace=False)]
    noms = np.array(NOMS)[RNG.choice(len(NOMS), n, replace=False)]
    user_ids = uids("Utilisateur", n)
    conn = dt_series(0, 21, n)
    maj = conn - pd.to_timedelta(RNG.integers(0, 72, n), unit="h")
    actif = RNG.random(n) > 0.08
    cin = [f"{chr(65 + i % 26)}{chr(65 + (i // 26) % 26)}{100000 + i:06d}"
           for i in range(n)]
    mdp = ["$2b$12$" + "".join(RNG.choice(list("abcdef0123456789"), 53))
           for _ in range(n)]

    put("Utilisateur",
        utilisateurID=user_ids,
        nom=[str(x) for x in noms],
        prenom=[str(x) for x in prenoms],
        email=[f"{slug(p)}.{slug(nm)}@{CFG['company']['domaine_email']}"
               for p, nm in zip(prenoms, noms)],
        CIN=cin,
        Adresse=[adresse(str(VILLES[int(RNG.integers(0, 4))])) for _ in range(n)],
        derniereConnexion=fmt(conn),
        actif=[bool(x) for x in actif],
        motDePasse=mdp,
        mise_a_jour=fmt(maj),
        id_role=[int(x) for x in role_ids])

    for r in ROLES:
        sub = r["NomRole"].replace(" ", "")
        ids = [user_ids[i] for i in range(n) if role_ids[i] == r["id_role"]]
        if len(ids) != V[sub]:
            raise ValueError(f"{sub}: {len(ids)} lignes pour {V[sub]} attendues")
        put(sub, utilisateurID=ids)
        META[sub] = ids

    META["user_ids"] = user_ids


def gen_produits():
    n_cat = V["categorieProduit"]
    cats = [
        ("Électronique grand public", "PIECE", (180, 3400),
         ["Casque audio", "Chargeur USB-C", "Enceinte Bluetooth", "Écran 24 pouces",
          "Souris sans fil", "Clavier mécanique"]),
        ("Électroménager", "PIECE", (450, 8200),
         ["Bouilloire", "Mixeur plongeant", "Fer à repasser", "Aspirateur",
          "Four micro-ondes", "Réfrigérateur compact"]),
        ("Textile & habillement", "PIECE", (45, 650),
         ["Polo coton", "Jean droit", "Veste légère", "Chemise oxford",
          "Pull col rond", "Chaussures de ville"]),
        ("Alimentaire sec", "CARTON", (60, 900),
         ["Riz long grain 5 kg", "Huile d'olive 1 L", "Semoule fine 2 kg",
          "Thé vert 500 g", "Conserve tomate 400 g", "Farine 5 kg"]),
        ("Boissons", "CARTON", (40, 420),
         ["Eau minérale pack 6 x 1,5 L", "Boisson énergisante pack 24",
          "Jus d'orange pack 12", "Thé glacé pack 6", "Café moulu pack 10",
          "Lait UHT pack 12"]),
        ("Hygiène & cosmétique", "CARTON", (90, 1400),
         ["Gel douche 750 ml", "Dentifrice pack 12", "Shampooing 400 ml",
          "Savon de Marseille", "Crème hydratante", "Déodorant pack 6"]),
        ("Papeterie & bureau", "PAQUET", (25, 380),
         ["Ramette A4 80 g", "Stylo bille boîte 50", "Cahier 200 pages",
          "Classeur à levier", "Marqueur permanent", "Bloc-notes A5"]),
        ("Quincaillerie", "PIECE", (18, 720),
         ["Marteau 500 g", "Boîte de vis inox", "Serrure encastrée",
          "Charnière inox", "Perceuse 650 W", "Mètre ruban 5 m"]),
        ("Jardinage", "PIECE", (35, 1600),
         ["Tuyau arrosage 20 m", "Sécateur professionnel", "Terreau 40 L",
          "Arrosoir 10 L", "Tondeuse thermique", "Gants de jardin"]),
        ("Auto & moto", "PIECE", (55, 2400),
         ["Huile moteur 5 W 30", "Balai essuie-glace", "Batterie 60 Ah",
          "Pneu tourisme 15\"", "Liquide de frein", "Filtre à air"]),
        ("Mobilier", "PIECE", (320, 5600),
         ["Chaise de bureau", "Table 4 places", "Étagère métallique",
          "Caisson mobile", "Armoire vestiaire", "Banc d'atelier"]),
        ("Emballage & conditionnement", "PAQUET", (30, 480),
         ["Carton double cannelure", "Film étirable 500 mm",
          "Palette EPAL", "Sachet kraft", "Ruban adhésif 50 m",
          "Calage papier"]),
        ("Informatique", "PIECE", (240, 4600),
         ["SSD 1 To", "Switch 8 ports", "Câble réseau Cat 6",
          "Onduleur 650 VA", "Webcam HD", "Station d'accueil USB-C"]),
        ("Sport & loisirs", "PIECE", (60, 1900),
         ["Tapis de yoga", "Haltères 5 kg", "Ballon de football",
          "Raquette de tennis", "Sac de randonnée 30 L", "Corde à sauter"]),
        ("Pièces détachées", "PIECE", (22, 980),
         ["Roulement à billes", "Courroie trapézoïdale", "Joint torique",
          "Filtre hydraulique", "Contacteur 24 V", "Vanne 1/2 pouce"]),
    ]

    cat_ids = uids("categorieProduit", n_cat)
    put("categorieProduit",
        idCategorie=cat_ids,
        nom=[c[0] for c in cats])

    n = V["Produit"]
    refs, libelles, prix, poids, volumes, unites, actifs, cat_of = ([] for _ in range(8))
    for i in range(n):
        if i < 3:
            cat = 4
            lib = ["Pack eau minérale 6 x 1,5 L", "Boisson énergisante 250 ml (pack 24)",
                   "Jus d'orange 1 L (pack 12)"][i]
            p, kg, m3 = [(46.0, 9.2, 0.0120), (178.0, 6.4, 0.0080),
                         (92.0, 12.5, 0.0150)][i]
        else:
            cat = i % 15
            bases = cats[cat][3]
            base = bases[(i // 15) % len(bases)]
            lib = f"{base} {MARQUES[i % len(MARQUES)]} {100 + i}"
            lo, hi = cats[cat][2]
            p = round(float(RNG.uniform(lo, hi)), 2)
            kg = round(float(RNG.gamma(2.0, 4.5) + 0.2), 3)
            m3 = round(float(RNG.gamma(2.0, 0.02) + 0.001), 4)
        refs.append(f"ADL-PRD-{i + 1:04d}")
        libelles.append(lib)
        prix.append(p)
        poids.append(kg)
        volumes.append(m3)
        unites.append(cats[cat][1])
        actifs.append(True if i < 3 else bool(RNG.random() > 0.04))
        cat_of.append(cat_ids[cat])

    prod_ids = uids("Produit", n)
    put("Produit",
        idProduit=prod_ids,
        reference=refs,
        libelle=libelles,
        prixUnitaire=prix,
        poids=poids,
        volume=volumes,
        unite=unites,
        actif=actifs,
        idCategorie=cat_of)

    META["prod_ids"] = prod_ids
    META["prod_ref"] = refs
    META["prod_lib"] = libelles
    META["prod_prix"] = np.array(prix)
    META["prod_poids"] = np.array(poids)
    META["prod_volume"] = np.array(volumes)


def gen_clients():
    n = V["client"]
    resp = META["ResponsableCommercial"]
    villes = np.array(VILLES)[RNG.choice(len(VILLES), n, p=VILLES_P)]
    segments = np.array(["GRAND_COMPTE", "PME", "REVENDEUR", "PARTICULIER"])[
        RNG.choice(4, n, p=[0.15, 0.40, 0.25, 0.20])]
    actif = RNG.random(n) > 0.03
    adresses = [adresse(str(v)) if RNG.random() > 0.05 else None for v in villes]

    noms, seen = [], set()
    for i in range(n):
        if segments[i] == "PARTICULIER":
            nm = (f"{PRENOMS[int(RNG.integers(0, len(PRENOMS)))]} "
                  f"{NOMS[int(RNG.integers(0, len(NOMS)))]}")
        else:
            base = (f"{FORMES[int(RNG.integers(0, len(FORMES)))]} "
                    f"{NOMS[int(RNG.integers(0, len(NOMS)))]} "
                    f"{ACTIVITES[int(RNG.integers(0, len(ACTIVITES)))]} {villes[i]}")
            nm = base
            k = 1
            while nm in seen:
                k += 1
                nm = f"{base} #{k}"
        seen.add(nm)
        noms.append(nm)

    client_ids = uids("client", n)
    put("client",
        idClient=client_ids,
        nom=noms,
        adresse=adresses,
        segment=[str(s) for s in segments],
        actif=[bool(x) for x in actif],
        idResponsableCommercial=[resp[i % len(resp)] for i in range(n)])

    META["client_ids"] = client_ids
    META["client_nom"] = noms
    META["client_ville"] = [str(v) for v in villes]
    META["client_addr"] = adresses
    META["client_seg"] = [str(s) for s in segments]
    META["client_resp"] = [resp[i % len(resp)] for i in range(n)]
    META["casablanca"] = np.where(villes == "Casablanca")[0]


def gen_fournisseurs():
    n = V["Fournisseur"]
    resp = META["ResponsableAchats"]
    noms, seen = [], set()
    for i in range(n):
        base = f"{NOMS[i % len(NOMS)]} {['Import', 'Industrie', 'Agro', 'Technologies', 'Logistique'][i % 5]}"
        nm = base
        k = 1
        while nm in seen:
            k += 1
            nm = f"{base} {k}"
        seen.add(nm)
        noms.append(nm)

    cond = [f"{int(RNG.choice([30, 45, 60]))} jours fin de mois",
            "30 jours net", None, "45 jours date de facture", "60 jours fin de mois"]
    f_ids = uids("Fournisseur", n)
    put("Fournisseur",
        idFournisseur=f_ids,
        nom=noms,
        adresse=[adresse(str(VILLES[int(RNG.integers(0, 6))])) for _ in range(n)],
        delaiApprovisionnementJours=[int(x) for x in RNG.integers(3, 22, n)],
        conditionsPaiement=[cond[int(RNG.integers(0, len(cond)))] for _ in range(n)],
        fiabiliteSimulee=[round(float(x), 2) for x in RNG.uniform(0.55, 0.99, n)],
        idResponsableAchats=[resp[i % len(resp)] for i in range(n)])

    META["fourn_ids"] = f_ids
    META["fourn_nom"] = noms


def gen_entrepots_stocks():
    n = V["Entrepot"]
    wh_ids = uids("Entrepot", n)
    put("Entrepot",
        idEntrepot=wh_ids,
        nom=[w["nom"] for w in WHS],
        adresse=[w["adresse"] for w in WHS],
        capacite=[float(w["capacite"]) for w in WHS],
        uniteCapacite=[w["uniteCapacite"] for w in WHS],
        actif=[True] * n)

    META["wh_ids"] = wh_ids
    META["wh_ville"] = [w["ville"] for w in WHS]
    META["wh_addr"] = [w["adresse"] for w in WHS]
    META["wh_casablanca"] = next(i for i, w in enumerate(WHS) if w["ville"] == "Casablanca")

    n_prod = V["Produit"]
    n_wh = n
    qte = np.clip(RNG.gamma(2.0, 55.0, n_prod * n_wh), 0, 900).round(2)
    maj = dt_series(0, 12, n_prod * n_wh)
    ver = RNG.integers(1, 41, n_prod * n_wh)

    sc = CFG["scenario_1_stockout"]
    w_cas = META["wh_casablanca"]
    for k in range(3):
        qte[k * n_wh + w_cas] = float(RNG.integers(sc["stock_min"], sc["stock_max"] + 1))

    stock_ids = uids("Stock", n_prod * n_wh)
    put("Stock",
        idStock=stock_ids,
        quantitePhysique=[float(x) for x in qte],
        derniereMaj=fmt(maj),
        version=[int(x) for x in ver],
        idProduit=[META["prod_ids"][p] for p in range(n_prod) for _ in range(n_wh)],
        idEntrepot=[wh_ids[w] for _ in range(n_prod) for w in range(n_wh)])

    META["stock_ids"] = stock_ids
    META["stock_qte"] = qte
    META["n_wh"] = n_wh
    META["stock_index"] = lambda p, w: p * n_wh + w


def gen_mouvements():
    n = V["MouvementStock"]
    n_stock = V["Stock"]
    stocks = META["stock_ids"]
    resp = META["ResponsableStocks"]
    idx = RNG.integers(0, n_stock, n)
    kinds = np.array(["ENTREE", "SORTIE", "TRANSFERT", "AJUSTEMENT"])[
        RNG.choice(4, n, p=[0.38, 0.42, 0.12, 0.08])]
    qte = np.round(RNG.uniform(1, 150, n), 2)
    dates = dt_series(0, HISTORY, n)
    refs = []
    for i in range(n):
        if RNG.random() < 0.2:
            refs.append(None)
        else:
            pref = "CMD-CL" if RNG.random() < 0.6 else "CMD-FR"
            refs.append(f"{pref}-{int(RNG.integers(1, 20000)):05d}")

    # Scénario 1 : 60 sorties récentes liées à l'afflux de commandes
    sc = CFG["scenario_1_stockout"]
    w_cas = META["wh_casablanca"]
    for j in range(sc["commandes_afflux"]):
        i = j
        idx[i] = META["stock_index"](j % 3, w_cas)
        kinds[i] = "SORTIE"
        qte[i] = float(RNG.integers(5, 26))
        refs[i] = f"CMD-CL-{90000 + j:05d}"

    put("MouvementStock",
        idMvmStock=uids("MouvementStock", n),
        type=[str(k) for k in kinds],
        quantite=[float(x) for x in qte],
        dateMouvement=fmt(dates),
        referenceOperation=refs,
        idStock=[stocks[i] for i in idx],
        idResponsableStocks=[resp[i % len(resp)] for i in range(n)])


def gen_vehicules():
    n = V["vehicule"]
    fleet = [(3500.0, 18.0, 10), (7500.0, 45.0, 12), (19000.0, 60.0, 8)]
    poids, vol = [], []
    for p, vv, count in fleet:
        poids += [p] * count
        vol += [vv] * count
    imms = [f"{10000 + i:05d}-{chr(65 + (i // 10) % 26)}-{i % 10}" for i in range(n)]
    v_ids = uids("vehicule", n)
    put("vehicule",
        idVehicule=v_ids,
        immatriculation=imms,
        capacitePoids=poids,
        capaciteVolume=vol,
        coutParKm=[round(float(x), 2) for x in RNG.uniform(4.5, 14.0, n)],
        disponible=[bool(x) for x in (RNG.random(n) > 0.2)])

    META["veh_ids"] = v_ids
    META["veh_poids"] = np.array(poids)
    META["veh_volume"] = np.array(vol)


# ---------------------------------------------------------------------------
# 4. Commandes clients & fournisseurs
# ---------------------------------------------------------------------------
def clip_max(idx, limit):
    lim = (pd.Timestamp(limit).to_datetime64() if np.isscalar(limit)
           or isinstance(limit, pd.Timestamp) else pd.DatetimeIndex(limit).values)
    return pd.DatetimeIndex(np.minimum(pd.DatetimeIndex(idx).values, lim))


def clip_min(idx, limit):
    lim = (pd.Timestamp(limit).to_datetime64() if np.isscalar(limit)
           or isinstance(limit, pd.Timestamp) else pd.DatetimeIndex(limit).values)
    return pd.DatetimeIndex(np.maximum(pd.DatetimeIndex(idx).values, lim))


def gen_commandes_clients():
    n = V["CommandeClient"]
    n_cli = V["client"]
    sc1, sc2 = CFG["scenario_1_stockout"], CFG["scenario_2_vrp"]
    n_forced = sc2["nb_commandes"] + sc1["commandes_afflux"]

    counts = {
        "LIVREE": int(n * 0.72),          # 13 320
        "EXPEDIEE": int(n * 0.10),        # 1 850
        "VALIDEE": int(n * 0.11) - n_forced,
        "EN_PREPARATION": int(n * 0.04),  # 740
        "ANNULEE": 0,
    }
    counts["ANNULEE"] = n - n_forced - sum(counts.values())
    rest = np.concatenate([np.array([k] * v, dtype=object)
                           for k, v in counts.items()])
    rest = rest[RNG.permutation(len(rest))]
    statuts = np.concatenate([np.array(["VALIDEE"] * n_forced, dtype=object), rest])
    if len(statuts) != n:
        raise ValueError("Répartition des statuts CommandeClient incohérente")

    ages = np.empty(n, dtype=int)
    for st, (lo, hi) in {"VALIDEE": (0, 6), "EN_PREPARATION": (0, 4),
                         "EXPEDIEE": (6, 20), "LIVREE": (25, HISTORY),
                         "ANNULEE": (5, HISTORY)}.items():
        m = statuts == st
        ages[m] = RNG.integers(lo, hi + 1, int(m.sum()))
    ages[:20] = RNG.integers(0, 5, 20)

    secs = RNG.integers(8 * 3600, 19 * 3600, n)
    cmd_dt = BASE - pd.to_timedelta(ages, unit="D") + pd.to_timedelta(secs, unit="s")

    cas = META["casablanca"]
    clients = RNG.integers(0, n_cli, n)
    clients[:n_forced] = RNG.choice(cas, n_forced, replace=False)

    adresses = []
    for i in range(n):
        if i < n_forced:
            adresses.append(adresse("Casablanca"))
        else:
            a = META["client_addr"][clients[i]]
            adresses.append(a if a else f"{META['client_ville'][clients[i]]}, Maroc")

    cmd_ids = uids("CommandeClient", n)
    put("CommandeClient",
        idCommande=cmd_ids,
        dateCommande=fmt(cmd_dt),
        statut=[str(s) for s in statuts],
        adresseLivraison=adresses,
        idClient=[META["client_ids"][c] for c in clients],
        idResponsableCommercial=[META["client_resp"][c] for c in clients])

    META["cmd_ids"] = cmd_ids
    META["cmd_dt"] = pd.DatetimeIndex(cmd_dt)
    META["cmd_statut"] = statuts
    META["cmd_client"] = clients
    META["cmd_addr"] = adresses


def gen_lignes_clients():
    n_cmd = V["CommandeClient"]
    n_ligne = V["LigneCommandeClient"]
    per = n_ligne // n_cmd
    if per * n_cmd != n_ligne:
        raise ValueError("LigneCommandeClient doit être un multiple de CommandeClient")
    n_prod = V["Produit"]
    prix_prod = META["prod_prix"]

    a = RNG.integers(0, n_prod, n_cmd)
    b = RNG.integers(0, n_prod, n_cmd)
    c = RNG.integers(0, n_prod, n_cmd)
    m = b == a
    b[m] = (b[m] + 1) % n_prod
    for _ in range(8):
        m = (c == a) | (c == b)
        if not m.any():
            break
        c[m] = (c[m] + 1) % n_prod
    prod_idx = np.stack([a, b, c], axis=1)[:, :per]

    qte = RNG.integers(1, 41, (n_cmd, per))
    remise = RNG.uniform(0, 0.12, (n_cmd, per))

    sc2 = CFG["scenario_2_vrp"]
    k = sc2["nb_commandes"]
    light = np.arange(3, 30)
    prod_idx[:k] = light[RNG.integers(0, len(light), (k, per))]
    qte[:k] = RNG.integers(10, 31, (k, per))
    storm = CFG["scenario_1_stockout"]["commandes_afflux"]
    prod_idx[k:k + storm] = (np.arange(storm)[:, None] + np.arange(per)[None, :]) % 3
    qte[k:k + storm] = RNG.integers(5, 26, (storm, per))

    prix = prix_prod[prod_idx] * (1 - remise)
    prix = np.round(prix, 2)
    montant = np.round(qte * prix, 2)

    order_idx = np.repeat(np.arange(n_cmd), per)
    totaux = np.bincount(order_idx, weights=montant.ravel(), minlength=n_cmd)

    put("LigneCommandeClient",
        idLigneClient=uids("LigneCommandeClient", n_ligne),
        quantite=[float(x) for x in qte.ravel()],
        prixUnitaire=[float(x) for x in prix.ravel()],
        idCommande=[META["cmd_ids"][i] for i in order_idx],
        idProduit=[META["prod_ids"][i] for i in prod_idx.ravel()])

    META["cmd_total"] = np.round(totaux, 2)
    META["ligne_prod_idx"] = prod_idx
    META["ligne_qte"] = qte


def gen_commandes_fournisseurs():
    n = V["commandeFournisseur"]
    n_ligne = V["ligneCommandeFournisseur"]
    per = n_ligne // n
    if per * n != n_ligne:
        raise ValueError("ligneCommandeFournisseur doit être un multiple")
    n_f = V["Fournisseur"]

    statuts = np.array(["RECEPTIONNEE"] * int(n * 0.60)
                       + ["EN_COURS"] * int(n * 0.20)
                       + ["CONFIRMEE"] * int(n * 0.15), dtype=object)
    statuts = np.concatenate([statuts, np.array(["ANNULEE"] * (n - len(statuts)),
                                                dtype=object)])
    statuts = statuts[RNG.permutation(n)]

    ages = np.empty(n, dtype=int)
    for st, (lo, hi) in {"RECEPTIONNEE": (35, HISTORY), "EN_COURS": (2, 30),
                         "CONFIRMEE": (0, 10), "ANNULEE": (10, HISTORY)}.items():
        m = statuts == st
        ages[m] = RNG.integers(lo, hi + 1, int(m.sum()))
    secs = RNG.integers(8 * 3600, 19 * 3600, n)
    dt = BASE - pd.to_timedelta(ages, unit="D") + pd.to_timedelta(secs, unit="s")

    resp = META["ResponsableAchats"]
    fourn = RNG.integers(0, n_f, n)
    wh = META["wh_ids"]

    ids = uids("commandeFournisseur", n)
    put("commandeFournisseur",
        idCmdFournisseur=ids,
        dateCommande=fmt(dt),
        dateReceptionPrevue=[None if st == "ANNULEE" else s_d(d + pd.Timedelta(days=int(dl)))
                             for d, dl, st in zip(dt, RNG.integers(3, 20, n), statuts)],
        statut=[str(s) for s in statuts],
        adresseReception=[META["wh_addr"][int(RNG.integers(0, len(wh)))]
                          for _ in range(n)],
        idFournisseur=[META["fourn_ids"][i] for i in fourn],
        idResponsableAchats=[resp[i % len(resp)] for i in range(n)])

    n_prod = V["Produit"]
    prod_idx = np.stack([RNG.integers(0, n_prod, n) for _ in range(per)], axis=1)
    qte = RNG.integers(5, 201, (n, per))
    prix_achat = np.round(META["prod_prix"][prod_idx] * RNG.uniform(0.55, 0.80, (n, per)), 2)
    montant = np.round(qte * prix_achat, 2)
    order_idx = np.repeat(np.arange(n), per)
    totaux = np.bincount(order_idx, weights=montant.ravel(), minlength=n)

    put("ligneCommandeFournisseur",
        idLigneCMD=uids("ligneCommandeFournisseur", n_ligne),
        quantite=[float(x) for x in qte.ravel()],
        prixAchatUnitaire=[float(x) for x in prix_achat.ravel()],
        idCmdFournisseur=[ids[i] for i in order_idx],
        idProduit=[META["prod_ids"][i] for i in prod_idx.ravel()])

    META["cf_ids"] = ids
    META["cf_dt"] = pd.DatetimeIndex(dt)
    META["cf_statut"] = statuts
    META["cf_fourn"] = fourn
    META["cf_total"] = np.round(totaux, 2)
    META["cf_addr"] = [w["adresse"] for w in WHS]


# ---------------------------------------------------------------------------
# 5. Expéditions, livraisons, historique
# ---------------------------------------------------------------------------
def gen_logistique():
    n_exp = V["Expedition"]
    statuts = META["cmd_statut"]
    eligible = np.where(np.isin(statuts, ["LIVREE", "EXPEDIEE"]))[0]
    if len(eligible) < n_exp:
        raise ValueError("Pas assez de commandes expédiables")
    order_idx = eligible[:n_exp]

    cmd_dt = META["cmd_dt"]
    exp_dt = cmd_dt[order_idx] + pd.to_timedelta(RNG.integers(0, 4, n_exp), unit="D") \
        + pd.to_timedelta(RNG.integers(0, 10, n_exp), unit="h")
    exp_dt = clip_max(exp_dt, REF - pd.Timedelta(hours=3))

    resp_log = META["ResponsableLogistique"]
    wh = META["wh_ids"]
    exp_wh = RNG.integers(0, len(wh), n_exp)
    exp_ids = uids("Expedition", n_exp)
    put("Expedition",
        idExpedition=exp_ids,
        dateCreation=fmt(exp_dt),
        adresseDepart=[META["wh_addr"][w] for w in exp_wh],
        idCommande=[META["cmd_ids"][i] for i in order_idx],
        idEntrepot=[wh[w] for w in exp_wh],
        idResponsableLogistique=[resp_log[i % len(resp_log)] for i in range(n_exp)])

    # --- Livraisons : une par expédition -------------------------------
    prev = exp_dt + pd.to_timedelta(RNG.integers(3, 8, n_exp), unit="D")
    prev = clip_max(prev, REF - pd.Timedelta(hours=2))

    is_done = statuts[order_idx] == "LIVREE"
    stat_liv = np.where(is_done,
                        np.where(RNG.random(n_exp) < 0.92, "LIVREE", "ECHEC"),
                        "EN_RETARD")
    echec = (stat_liv == "ECHEC")

    real = prev + pd.to_timedelta(RNG.integers(1, 4, n_exp), unit="D")
    real = clip_max(real, REF - pd.Timedelta(hours=1))
    real = clip_min(real, prev)
    has_real = is_done  # LIVREE et ECHEC ont une date réelle (tentative)

    veh = META["veh_ids"]
    veh_idx = RNG.integers(0, len(veh), n_exp)
    veh_null = RNG.random(n_exp) < 0.05
    resp_null = RNG.random(n_exp) < 0.10

    liv_ids = uids("Livraison", n_exp)
    put("Livraison",
        idLivraison=liv_ids,
        datePrevue=fmt(prev),
        dateReelle=[s_dt(r) if h else None for r, h in zip(real, has_real)],
        statut=[str(s) for s in stat_liv],
        adresseLivraison=[META["cmd_addr"][i] for i in order_idx],
        idExpedition=exp_ids,
        idVehicule=[None if v else veh[i] for i, v in zip(veh_idx, veh_null)],
        idResponsableLogistique=[None if r else resp_log[i % len(resp_log)]
                                 for i, r in zip(range(n_exp), resp_null)])

    # --- 3 événements par livraison (PLANIFIEE -> EN_COURS -> final) ----
    e1 = prev - pd.Timedelta(days=2)
    e2 = prev
    e3 = np.where(has_real, real,
                  clip_max(prev + pd.Timedelta(days=1), REF - pd.Timedelta(hours=1)))
    e3 = clip_min(e3, e2)

    n_evt = 3 * n_exp
    liv_ref = np.repeat(np.arange(n_exp), 3)
    ancien = np.tile(np.array([None, "PLANIFIEE", "EN_COURS"], dtype=object), n_exp)
    nouveau = np.empty(3 * n_exp, dtype=object)
    nouveau[0::3] = "PLANIFIEE"
    nouveau[1::3] = "EN_COURS"
    nouveau[2::3] = stat_liv
    dates = np.empty(3 * n_exp, dtype="datetime64[ns]")
    dates[0::3] = pd.DatetimeIndex(e1).values
    dates[1::3] = pd.DatetimeIndex(e2).values
    dates[2::3] = pd.DatetimeIndex(e3).values

    resp_evt = [resp_log[i % len(resp_log)] for i in range(n_exp)]
    put("evenementLivraison",
        idevenement=uids("evenementLivraison", n_evt),
        ancienStatut=[None if a is None else str(a) for a in ancien],
        nouveauStatut=[str(x) for x in nouveau],
        date=fmt(pd.DatetimeIndex(dates)),
        idLivraison=[liv_ids[i] for i in liv_ref],
        idResponsableLogistique=[resp_evt[i] for i in liv_ref])

    META["exp_ids"] = exp_ids
    META["exp_order"] = order_idx
    META["exp_dt"] = exp_dt
    META["liv_ids"] = liv_ids
    META["liv_prev"] = prev
    META["liv_real"] = real
    META["liv_statut"] = stat_liv
    META["liv_veh_idx"] = veh_idx
    META["liv_has_real"] = has_real


# ---------------------------------------------------------------------------
# 6. Facturation & paiements simulés
# ---------------------------------------------------------------------------
def gen_factures():
    sc3 = CFG["scenario_3_cashflow"]
    n_cli = CFG["splits"]["Facture"]["client"]
    n_frn = CFG["splits"]["Facture"]["fournisseur"]
    statuts, cmd_dt = META["cmd_statut"], META["cmd_dt"]
    totaux = META["cmd_total"]
    livree = np.where(statuts == "LIVREE")[0]
    fin = META["ResponsableFinancier"]

    age = (REF - cmd_dt).days
    anciennes = livree[age[livree] >= 45]
    scen_cli = anciennes[np.argsort(-totaux[anciennes])[:sc3["factures_client"]]]
    reste = np.setdiff1d(livree, scen_cli)
    reg_cli = RNG.choice(reste, n_cli - len(scen_cli), replace=False)

    ordre_all = np.concatenate([scen_cli, reg_cli])
    dates_cli = []
    for i, o in enumerate(ordre_all):
        if i < len(scen_cli):
            dates_cli.append(s_d(REF - pd.Timedelta(days=20)))
        else:
            d = cmd_dt[o] + pd.Timedelta(days=int(RNG.integers(1, 7)))
            dates_cli.append(s_d(min(d, REF)))

    cf_statut, cf_dt, cf_total = META["cf_statut"], META["cf_dt"], META["cf_total"]
    recept = np.where(cf_statut == "RECEPTIONNEE")[0]
    agef = (REF - cf_dt).days
    anciennes_f = recept[agef[recept] >= 45]
    # Factures fournisseurs de gamme médiane : le total reste inférieur aux
    # créances clients, ce qui rend l'écart de trésorerie lisible.
    pool_f = anciennes_f[np.argsort(cf_total[anciennes_f])]
    lo = int(len(pool_f) * 0.50)
    hi = min(len(pool_f), max(lo + 3 * sc3["factures_fournisseur"],
                              int(len(pool_f) * 0.65)))
    bande = pool_f[lo:hi]
    scen_frn = RNG.choice(bande, sc3["factures_fournisseur"], replace=False)
    reste_f = np.setdiff1d(recept, scen_frn)
    reg_frn = RNG.choice(reste_f, n_frn - len(scen_frn), replace=False)

    ordre_frn = np.concatenate([scen_frn, reg_frn])
    dates_frn = []
    for i, o in enumerate(ordre_frn):
        if i < len(scen_frn):
            dates_frn.append(s_d(REF - pd.Timedelta(days=27)))
        else:
            d = cf_dt[o] + pd.Timedelta(days=int(RNG.integers(1, 7)))
            dates_frn.append(s_d(min(d, REF)))

    n = n_cli + n_frn
    ids = uids("Facture", n)
    sim = [None if RNG.random() > 0.15 else f"SIM-2026-{int(RNG.integers(1, 900)):04d}"
           for _ in range(n)]

    put("Facture",
        idFacture=ids,
        date=dates_cli + dates_frn,
        montant=[float(x) for x in np.concatenate([totaux[ordre_all], cf_total[ordre_frn]])],
        referenceSimulation=sim,
        idFournisseur=[None] * n_cli + [META["fourn_ids"][META["cf_fourn"][o]] for o in ordre_frn],
        idClient=[META["client_ids"][META["cmd_client"][o]] for o in ordre_all] + [None] * n_frn,
        idCommande=[META["cmd_ids"][o] for o in ordre_all] + [None] * n_frn,
        idCmdFournisseur=[None] * n_cli + [META["cf_ids"][o] for o in ordre_frn],
        idResponsableFinancier=[fin[i % len(fin)] for i in range(n)])

    META["fact_ids"] = ids
    META["fact_date"] = dates_cli + dates_frn
    META["fact_montant"] = np.concatenate([totaux[ordre_all], cf_total[ordre_frn]])
    META["scen3_client_idx"] = np.arange(len(scen_cli))
    META["scen3_fourn_idx"] = np.arange(n_cli, n_cli + len(scen_frn))
    META["order_of_scen_cli"] = scen_cli
    META["order_of_scen_frn"] = scen_frn


def gen_paiements():
    n = V["PaiementSimule"]
    fin = META["ResponsableFinancier"]
    n_cli = CFG["splits"]["Facture"]["client"]
    montants = META["fact_montant"][:n_cli]
    dates = np.array(META["fact_date"][:n_cli])
    age_fact = (REF - pd.to_datetime(dates)).days
    candidats = np.where((age_fact >= 30) & (age_fact <= 150))[0]
    picks = candidats[np.argsort(-montants[candidats])][:n]

    ids = uids("PaiementSimule", n)
    rows_date, rows_montant = [], []
    for k, i in enumerate(picks):
        d = pd.Timestamp(dates[i]) + pd.Timedelta(days=int(RNG.integers(4, 18)))
        d = min(d, REF - pd.Timedelta(days=1))
        rows_date.append(s_d(d))
        rows_montant.append(round(float(montants[i] * RNG.uniform(0.35, 0.85)), 2))

    put("PaiementSimule",
        idPaiementSI=ids,
        date=rows_date,
        montant=rows_montant,
        referencceSimulation=[f"SIM-PAY-2026-{k + 1:03d}" for k in range(n)],
        idFacture=[META["fact_ids"][i] for i in picks],
        idResponsableFinancier=[fin[k % len(fin)] for k in range(n)])

    META["pay_ids"] = ids


# ---------------------------------------------------------------------------
# 7. Documents PDF (scénario 4 — RAG) et table DocumentPDF
# ---------------------------------------------------------------------------
def pdf_styles():
    ss = getSampleStyleSheet()
    bleu = colors.HexColor("#1F3A5F")
    return {
        "title": ParagraphStyle("T", parent=ss["Title"], fontName="Helvetica-Bold",
                                fontSize=15, leading=19, spaceAfter=8, textColor=bleu),
        "h2": ParagraphStyle("H2", parent=ss["Heading2"], fontName="Helvetica-Bold",
                             fontSize=11, leading=14, spaceBefore=9, spaceAfter=3,
                             textColor=bleu),
        "body": ParagraphStyle("B", parent=ss["BodyText"], fontName="Helvetica",
                               fontSize=9.2, leading=12.6, alignment=4, spaceAfter=5),
        "cell": ParagraphStyle("C", parent=ss["BodyText"], fontName="Helvetica",
                               fontSize=8.4, leading=10.6),
        "small": ParagraphStyle("S", parent=ss["BodyText"], fontName="Helvetica",
                                fontSize=7.6, leading=9.6,
                                textColor=colors.HexColor("#4A5568")),
    }


def _deco(canvas, doc, court):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.6)
    canvas.setFillColor(colors.HexColor("#4A5568"))
    canvas.drawString(20 * mm, A4[1] - 12 * mm,
                      f"Atlas Distribution Logistics — {court}")
    canvas.drawRightString(A4[0] - 20 * mm, A4[1] - 12 * mm, "Document synthétique — SSAI")
    canvas.setStrokeColor(colors.HexColor("#CBD5E0"))
    canvas.line(20 * mm, A4[1] - 14 * mm, A4[0] - 20 * mm, A4[1] - 14 * mm)
    canvas.line(20 * mm, 14 * mm, A4[0] - 20 * mm, 14 * mm)
    canvas.drawString(20 * mm, 9 * mm, "Casablanca, Maroc — usage pédagogique")
    canvas.drawRightString(A4[0] - 20 * mm, 9 * mm, f"Page {doc.page}")
    canvas.restoreState()


def _table(rows, widths, header=True):
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.4),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#A0AEC0")),
    ]
    if header:
        style += [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]
    t.setStyle(TableStyle(style))
    return t


def _build_pdf(path, court, story):
    doc = BaseDocTemplate(str(path), pagesize=A4, leftMargin=20 * mm,
                          rightMargin=20 * mm, topMargin=22 * mm,
                          bottomMargin=20 * mm, title=court,
                          author="Atlas Distribution Logistics",
                          # invariant=1 fige les dates / ID internes du PDF afin
                          # que deux générations produisent des octets identiques.
                          invariant=1)
    frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame],
                                       onPage=lambda c, d: _deco(c, d, court))])
    doc.build(story)
    return doc.page


def _signature_table(st, noms):
    noms = [xesc(str(n)) for n in noms]
    data = [["Pour Atlas Distribution Logistics", "Pour le cocontractant"],
            [f"Nom : {noms[0]}\nQualité : Direction des achats", f"Nom : {noms[1]}\nQualité : Représentant légal"],
            ["Date : ______________", "Date : ______________"]]
    t = Table([[Paragraph(str(c), st["cell"]) for c in row] for row in data],
              colWidths=[85 * mm, 85 * mm])
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#A0AEC0")),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("TOPPADDING", (0, 0), (-1, -1), 4),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]))
    return t


def _story_contrat_fournisseur(st, idx, fourn, wh):
    fourn, wh = xesc(fourn), xesc(wh)
    sc = CFG["scenario_4_rag"]
    story = [
        Paragraph("Contrat cadre d'approvisionnement", st["title"]),
        Paragraph(f"Référence : ADL-CTR-FRS-2026-{idx:03d} — Fournisseur : {fourn}", st["small"]),
        Spacer(1, 5),
        Paragraph("<b>Entre les soussignés</b>", st["body"]),
        Paragraph("Atlas Distribution Logistics, SARL AU au capital de 5 000 000 MAD, "
                  "siège social Zone industrielle Sidi Bernoussi, Lot 214, Casablanca, "
                  "immatriculée au registre du commerce de Casablanca, ci-après « l'Acheteur » ;", st["body"]),
        Paragraph(f"et {fourn}, fournisseur référencé au portefeuille achats de l'Acheteur, "
                  "ci-après « le Fournisseur ».", st["body"]),
        Paragraph("1. Objet du contrat", st["h2"]),
        Paragraph("Le présent contrat définit les conditions dans lesquelles le Fournisseur "
                  "approvisionne l'Acheteur en produits référencés au catalogue ADL. Il couvre "
                  "les commandes émises par le service achats via l'ERP SmartSupply AI et "
                  "s'applique aux livraisons réalisées sur les entrepôts de Casablanca, Tanger, "
                  "Salé, Marrakech et Fès.", st["body"]),
        Paragraph("2. Durée et reconduction", st["h2"]),
        Paragraph("Le contrat est conclu pour une durée de douze mois à compter de sa date de "
                  "signature. Il est renouvelable par tacite reconduction par périodes de douze "
                  "mois, sauf dénonciation par l'une des parties avec un préavis de soixante (60) jours.", st["body"]),
        Paragraph("3. Conditions commerciales", st["h2"]),
    ]
    lignes = [["Produit", "Unité", "Volume annuel", "Prix unitaire (MAD)"]]
    for j in range(3):
        lib = META["prod_lib"][(idx * 3 + j) % len(META["prod_lib"])]
        lignes.append([xesc(lib[:52]), "CARTON", f"{1200 + 150 * j}",
                       f"{180.00 + 37.5 * j:.2f}"])
    story.append(_table(lignes, [78 * mm, 18 * mm, 30 * mm, 44 * mm]))
    story += [
        PageBreak(),
        Paragraph("4. Conditions de paiement", st["h2"]),
        Paragraph("Les factures sont établies à réception de la marchandise et sont payables à "
                  "<b>30 jours fin de mois</b> par virement bancaire sur le compte communiqué par "
                  "le Fournisseur. Conformément à l'article 78 de la loi 15-95 relative au code de "
                  "commerce, tout retard de paiement entraîne de plein droit une pénalité de "
                  "<b>1,5 % par tranche de 48 heures</b> de retard, calculée sur le montant TTC "
                  "restant dû, ainsi qu'une indemnité forfaitaire de recouvrement de 500 MAD.", st["body"]),
        Paragraph("5. Logistique et réception", st["h2"]),
        Paragraph("Les livraisons sont réalisées au plus tard à la date de réception prévue dans "
                  "la commande. Le Fournisseur respecte les créneaux de déchargement de l'entrepôt "
                  f"destinataire ({wh}) et fournit un bon de livraison mentionnant le numéro de "
                  "commande, les quantités et les numéros de lot. Tout écart constaté fait l'objet "
                  "d'une réserve écrite dans les 48 heures.", st["body"]),
        Paragraph("6. Qualité et conformité", st["h2"]),
        Paragraph("Le Fournisseur garantit la conformité des produits aux normes marocaines en "
                  "vigueur (IMANOR) et s'engage à remplacer sous quinze (15) jours tout article "
                  "reconnu non conforme. Le taux de service minimum contractuel est fixé à 95 %.", st["body"]),
        Paragraph("7. Confidentialité et protection des données", st["h2"]),
        Paragraph("Les parties s'engagent à préserver la confidentialité des informations "
                  "échangées, y compris les volumes, prix et conditions commerciales. Aucune "
                  "donnée à caractère personnel réelle n'est traitée dans le cadre du présent "
                  "contrat pédagogique.", st["body"]),
        Paragraph("8. Litiges", st["h2"]),
        Paragraph("Tout différend est soumis, à défaut d'accord amiable, au tribunal de commerce "
                  "de Casablanca. Le droit marocain est applicable.", st["body"]),
        Spacer(1, 12),
        _signature_table(st, [fourn, "Représentant du Fournisseur"]),
    ]
    return story


def _story_procedure(st, idx, wh):
    wh = xesc(wh)
    story = [
        Paragraph("Procédure opérationnelle de réception et de stockage", st["title"]),
        Paragraph(f"Document : ADL-PRO-{idx:03d} — Entrepôt : {wh} — Version 2.1", st["small"]),
        Spacer(1, 5),
        Paragraph("1. Objet et périmètre", st["h2"]),
        Paragraph("Cette procédure décrit les étapes de réception, de contrôle, d'adressage et "
                  "de mise à disposition des marchandises au sein de l'entrepôt. Elle s'applique "
                  "à l'ensemble des opérateurs logistiques et aux transporteurs mandatés par "
                  "Atlas Distribution Logistics.", st["body"]),
        Paragraph("2. Réception physique", st["h2"]),
        Paragraph("Aucun déchargement n'est autorisé sans rendez-vous confirmé dans le module "
                  "transport de l'ERP. L'opérateur vérifie l'immatriculation du véhicule, "
                  "l'heure d'arrivée et le bon de livraison fournisseur. Le quai est attribué "
                  "selon la famille de produits (sec, frais, volumineux).", st["body"]),
        Paragraph("3. Contrôle qualité et quantitatif", st["h2"]),
        Paragraph("Le contrôle porte sur le nombre de colis, l'état de l'emballage, la "
                  "conformité des références et des lots, ainsi que sur la date limite "
                  "d'utilisation. Un contrôle par échantillonnage de 5 % est réalisé sur les "
                  "palettes complètes ; tout écart est consigné dans le registre des non-conformités.", st["body"]),
    ]
    rows = [["Étape", "Responsable", "Délai cible", "Indicateur"],
            ["Réception physique", "Agent de quai", "30 min", "Taux de rendez-vous respectés"],
            ["Contrôle qualité", "Contrôleur réception", "45 min", "Taux de non-conformité"],
            ["Adressage", "Chef d'équipe", "20 min", "Exactitude d'adressage"],
            ["Mise à disposition", "Gestionnaire de stock", "2 h", "Taux de service"]]
    story.append(_table(rows, [45 * mm, 42 * mm, 28 * mm, 55 * mm]))
    story += [
        Paragraph("4. Stockage et adressage", st["h2"]),
        Paragraph("Chaque référence reçoit une adresse logique de la forme Allée-Rayon-Position. "
                  "La rotation ABC détermine la zone de picking : les références A sont placées "
                  "en zone frontale, les références C en masse. Les produits chimiques sont "
                  "stockés dans une zone ventilée dédiée, séparée des denrées alimentaires.", st["body"]),
        PageBreak(),
        Paragraph("5. Préparation de commandes", st["h2"]),
        Paragraph("Les listes de prélèvement sont générées par vague de 12 commandes. Le "
                  "préparateur scanne chaque code-barres ; un contrôle final par pesée est "
                  "réalisé avant fermeture des colis. Les commandes prioritaires (segment "
                  "Grand Compte) sont préparées en moins de deux heures.", st["body"]),
        Paragraph("6. Expédition et chargement", st["h2"]),
        Paragraph("Le chargement respecte le plan de tournée issu de l'optimisation VRP. "
                  "Les colis sont filmés et étiquetés par destination. Le bon de livraison "
                  "et le bordereau de transport sont édités et remis au chauffeur.", st["body"]),
        Paragraph("7. Traçabilité et gestion des stocks", st["h2"]),
        Paragraph("Tout mouvement de stock est enregistré dans SmartSupply AI avec le type "
                  "(entrée, sortie, transfert, ajustement), la quantité et l'opérateur. Un "
                  "inventaire tournant couvre 20 % des références chaque mois ; un inventaire "
                  "annuel complet est réalisé en décembre.", st["body"]),
        Paragraph("8. Sécurité et conditions de travail", st["h2"]),
        Paragraph("Le port des équipements de protection individuelle est obligatoire en zone "
                  "de réception et de préparation. Les chariots élévateurs sont conduits "
                  "uniquement par des caristes titulaires de l'autorisation interne. Les issues "
                  "de secours sont dégagées en permanence.", st["body"]),
        Paragraph("9. Annexes", st["h2"]),
        Paragraph("Annexe A — Registre des non-conformités. Annexe B — Plan d'adressage. "
                  "Annexe C — Fiche de contrôle qualité. Annexe D — Procédure d'inventaire.", st["body"]),
    ]
    return story


def _story_bon_livraison(st, idx, client, adresse, ref_cmd):
    client, adresse, ref_cmd = xesc(client), xesc(adresse), xesc(ref_cmd)
    story = [
        Paragraph("Bon de livraison", st["title"]),
        Paragraph(f"BL n° ADL-BL-2026-{idx:04d}", st["small"]),
        Spacer(1, 6),
        _table([
            ["Client", client],
            ["Adresse de livraison", adresse],
            ["Commande client", ref_cmd],
            ["Date de livraison prévue", s_d(REF - pd.Timedelta(days=idx % 12))],
            ["Transporteur", "Atlas Distribution Logistics — flotte propre"],
        ], [45 * mm, 125 * mm], header=False),
        Spacer(1, 8),
        Paragraph("Détail des articles livrés", st["h2"]),
    ]
    rows = [["Réf.", "Désignation", "Qté", "Unité", "Poids (kg)"]]
    for j in range(6):
        p = (idx * 7 + j) % 200
        rows.append([META["prod_ref"][p], xesc(META["prod_lib"][p][:58]),
                     str(4 + j * 3), "CARTON", f"{META['prod_poids'][p] * 4:.2f}"])
    story.append(_table(rows, [26 * mm, 84 * mm, 16 * mm, 18 * mm, 26 * mm]))
    story += [
        Paragraph("Le destinataire reconnaît avoir reçu les articles mentionnés ci-dessus en "
                  "bon état apparent. Toute réserve doit être formulée par écrit sur le présent "
                  "document au moment de la livraison, puis confirmée par courrier dans les "
                  "48 heures conformément aux conditions générales de vente.", st["body"]),
        PageBreak(),
        Paragraph("Conditions de réception", st["h2"]),
        Paragraph("1. Vérification des colis : le nombre de colis doit correspondre au "
                  "récapitulatif ci-dessus. 2. Vérification des références : le client contrôle "
                  "les références et quantités dans un délai de 24 heures. 3. Réserves : les "
                  "dommages visibles sont photographiés et signalés au service client. "
                  "4. Retour : toute marchandise refusée est reprise par le chauffeur et "
                  "enregistrée en retour dans l'ERP.", st["body"]),
        Paragraph("Informations de facturation", st["h2"]),
        Paragraph("La facture correspondante est émise par le service financier d'Atlas "
                  "Distribution Logistics et payable selon les conditions négociées au contrat "
                  "(60 jours pour les clients Grand Compte, 30 jours pour les PME).", st["body"]),
        Spacer(1, 14),
        _table([["Nom du réceptionnaire", "Signature et cachet"],
                ["", ""]], [90 * mm, 80 * mm]),
    ]
    return story


def _story_affacturage(st, idx, client):
    client = xesc(client)
    story = [
        Paragraph("Contrat d'affacturage (cession de créances)", st["title"]),
        Paragraph(f"Référence : ADL-AFF-2026-{idx:03d} — Client cédé : {client}", st["small"]),
        Spacer(1, 5),
        Paragraph("1. Parties", st["h2"]),
        Paragraph("Atlas Distribution Logistics, ci-après « le Cédant », et la société "
                  "d'affacturage partenaire, ci-après « le Factor », conviennent des modalités "
                  "de cession des créances nées des ventes de marchandises réalisées par le Cédant.", st["body"]),
        Paragraph("2. Objet et périmètre", st["h2"]),
        Paragraph("Le Cédant cède au Factor, à titre de garantie et de financement, les factures "
                  "émises sur les clients Grand Compte et PME, à l'exclusion des créances "
                  "litigieuses ou échues depuis plus de 90 jours. La cession est notifiée selon "
                  "les modalités prévues au contrat cadre.", st["body"]),
        Paragraph("3. Financement et commission", st["h2"]),
        Paragraph("Le Factor met à disposition 90 % du montant TTC des factures cédées dans un "
                  "délai de 48 heures ouvrées. Une commission de financement de 1,2 % par mois "
                  "est prélevée, complétée d'une commission de gestion de 0,35 % par facture. "
                  "En cas de retard de paiement du client, une pénalité de 1,5 % par tranche "
                  "de 48 heures est appliquée conformément aux conditions générales.", st["body"]),
        Paragraph("4. Garantie et recours", st["h2"]),
        Paragraph("La cession est consentie avec recours partiel : le Factor supporte le risque "
                  "d'insolvabilité à hauteur de 80 % du montant cédé. Le Cédant conserve la "
                  "charge du recouvrement amiable pendant 30 jours avant transfert au service "
                  "contentieux du Factor.", st["body"]),
        PageBreak(),
        Paragraph("5. Échéancier prévisionnel", st["h2"]),
    ]
    rows = [["Facture", "Montant TTC (MAD)", "Échéance", "Montant financé (MAD)"]]
    for j in range(5):
        m = 48000 + 17500 * j + idx * 900
        rows.append([f"ADL-FAC-2026-{(idx * 5 + j + 1):05d}", f"{m:,.2f}",
                     s_d(REF + pd.Timedelta(days=15 + 5 * j)), f"{m * 0.9:,.2f}"])
    story.append(_table(rows, [42 * mm, 44 * mm, 34 * mm, 50 * mm]))
    story += [
        Paragraph("6. Obligations du Cédant", st["h2"]),
        Paragraph("Le Cédant garantit l'existence et la validité des créances cédées, s'engage "
                  "à ne pas les céder à un tiers et à informer le Factor de toute contestation "
                  "dans les 5 jours ouvrés. Il fournit mensuellement un état des créances et "
                  "des règlements reçus.", st["body"]),
        Paragraph("7. Durée, résiliation et droit applicable", st["h2"]),
        Paragraph("Le contrat est conclu pour une durée d'un an renouvelable. Il peut être "
                  "résilié par l'une des parties avec un préavis de 30 jours. Le droit marocain "
                  "est applicable et tout litige relève du tribunal de commerce de Casablanca.", st["body"]),
        Spacer(1, 12),
        _signature_table(st, [client, "Représentant du Factor"]),
    ]
    return story


def gen_documents():
    """40 PDF multi-sections + 40 lignes DocumentPDF (statut EN_ATTENTE)."""
    sc = CFG["scenario_4_rag"]
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    st = pdf_styles()
    types = [("contrat_fournisseur", sc["types"]["contrat_fournisseur"]),
             ("procedure_entrepot", sc["types"]["procedure_entrepot"]),
             ("bon_livraison", sc["types"]["bon_livraison"]),
             ("contrat_affacturage", sc["types"]["contrat_affacturage"])]

    docs = []
    k = 0
    for typ, count in types:
        for j in range(count):
            k += 1
            if typ == "contrat_fournisseur":
                fourn = META["fourn_nom"][k % len(META["fourn_nom"])]
                titre = f"Contrat cadre d'approvisionnement — {fourn}"
                story = _story_contrat_fournisseur(st, k, fourn, WHS[k % len(WHS)]["nom"])
                court = "Contrat fournisseur"
            elif typ == "procedure_entrepot":
                wh = WHS[k % len(WHS)]
                titre = f"Procédure de réception et stockage — {wh['nom']}"
                story = _story_procedure(st, k, wh["nom"])
                court = "Procédure entrepôt"
            elif typ == "bon_livraison":
                cli = META["client_nom"][k * 3 % len(META["client_nom"])]
                adr = META["client_addr"][k * 3 % len(META["client_addr"])] \
                    or "Casablanca, Maroc"
                titre = f"Bon de livraison — {cli}"
                story = _story_bon_livraison(st, k, cli, adr,
                                             f"ADL-CMD-2026-{100000 + k:06d}")
                court = "Bon de livraison"
            else:
                cli = META["client_nom"][(k * 5) % len(META["client_nom"])]
                titre = f"Contrat d'affacturage — {cli}"
                story = _story_affacturage(st, k, cli)
                court = "Contrat d'affacturage"

            name = f"SC4_{typ}_{j + 1:02d}.pdf"
            path = PDF_DIR / name
            pages = _build_pdf(path, court, story)
            docs.append({
                "type": typ,
                "titre": titre,
                "fichier": name,
                "emplacement": f"{CFG['paths']['pdfs']}/{name}",
                "pages": int(pages),
                "octets": path.stat().st_size,
            })

    n = V["DocumentPDF"]
    if len(docs) != n:
        raise ValueError(f"{len(docs)} PDF générés pour {n} DocumentPDF attendus")

    origines = ["PORTAIL_FOURNISSEUR", "SIRH_LOGISTIQUE", "ERP_ATLAS", "SCAN_ATELIER", None]
    doc_ids = uids("DocumentPDF", n)
    put("DocumentPDF",
        id=doc_ids,
        titre=[d["titre"] for d in docs],
        emplacement=[d["emplacement"] for d in docs],
        origine=[origines[i % len(origines)] for i in range(n)],
        version=["2.1" if i % 4 == 0 else "1.0" for i in range(n)],
        statutIndexation=[sc["statutIndexation"]] * n,
        dateAjout=fmt(dt_series(2, 60, n)),
        dateIndexation=[None] * n)

    for d, i in zip(docs, doc_ids):
        d["id"] = i
    META["docs"] = docs
    META["doc_ids"] = doc_ids

    # Les 4 tables du pipeline RAG restent vides (traitement SSAI-55).
    put("PassageDocument", **{c: [] for c in COLUMNS["PassageDocument"]})
    put("questionDocumentaire", **{c: [] for c in COLUMNS["questionDocumentaire"]})
    put("reponseRAG", **{c: [] for c in COLUMNS["reponseRAG"]})
    put("Citation", **{c: [] for c in COLUMNS["Citation"]})


# ---------------------------------------------------------------------------
# 8. Scénarios témoins
# ---------------------------------------------------------------------------
def build_witness() -> dict:
    sc1, sc2, sc3, sc4 = (CFG["scenario_1_stockout"], CFG["scenario_2_vrp"],
                          CFG["scenario_3_cashflow"], CFG["scenario_4_rag"])
    n_wh = META["n_wh"]
    w_cas = META["wh_casablanca"]
    idx_poids, idx_vol = META["ligne_prod_idx"], META["prod_poids"]

    # --- Scénario 1 : risque de rupture --------------------------------
    prod_rows = []
    for p in range(3):
        s = META["stock_index"](p, w_cas)
        ventes = int(META["ligne_qte"][20:80][idx_poids[20:80] == p].sum())
        prod_rows.append({
            "idProduit": META["prod_ids"][p],
            "reference": META["prod_ref"][p],
            "libelle": META["prod_lib"][p],
            "idStock": META["stock_ids"][s],
            "quantitePhysique": float(META["stock_qte"][s]),
            "seuilReapprovisionnement": float(sc1["seuil_reapprovisionnement"]),
            "ventes7j": ventes,
        })
    surge_ids = [META["cmd_ids"][i] for i in range(20, 20 + sc1["commandes_afflux"])]
    scen1 = {
        "description": ("3 références à stock résiduel (3-12 unités) à Casablanca et afflux "
                        "de 60 commandes clients sur les 7 derniers jours"),
        "entrepot": {"id": META["wh_ids"][w_cas], "ville": "Casablanca",
                     "nom": WHS[w_cas]["nom"]},
        "produits": prod_rows,
        "afflux": {
            "nbCommandes": len(surge_ids),
            "nbLignes": 3 * len(surge_ids),
            "quantiteTotale": int(META["ligne_qte"][20:80].sum()),
            "commandeIds": surge_ids,
        },
    }

    # --- Scénario 2 : tournée VRP --------------------------------------
    k = sc2["nb_commandes"]
    weights = [(META["ligne_qte"][i] * META["prod_poids"][idx_poids[i]]).sum() for i in range(k)]
    volumes = [(META["ligne_qte"][i] * META["prod_volume"][idx_poids[i]]).sum() for i in range(k)]
    dispo_bool = np.array(DATA["vehicule"]["disponible"])
    # Flotte mobilisée : un véhicule de chaque tonnage (19 t, 7,5 t, 3,5 t)
    dispo = []
    for cap in sorted(set(META["veh_poids"].tolist()), reverse=True):
        cand = np.where(dispo_bool & (META["veh_poids"] == cap))[0]
        if len(cand):
            dispo.append(int(cand[0]))
    dispo = np.array(dispo[:sc2["nb_vehicules_mobilises"]])
    cap_p = [float(META["veh_poids"][v]) for v in dispo]
    cap_v = [float(META["veh_volume"][v]) for v in dispo]
    loads_p, loads_v = [0.0] * len(dispo), [0.0] * len(dispo)
    assigns = [[] for _ in dispo]
    # Répartition équilibrée (round-robin pondéré par la capacité), puis
    # contrôle strict de la charge de chaque véhicule.
    ordre = sorted(range(k), key=lambda x: -weights[x])
    for pos, i in enumerate(ordre):
        essais = [(pos + j) % len(dispo) for j in range(len(dispo))]
        for j in essais:
            if loads_p[j] + weights[i] <= cap_p[j] and loads_v[j] + volumes[i] <= cap_v[j]:
                assigns[j].append(i)
                loads_p[j] += float(weights[i])
                loads_v[j] += float(volumes[i])
                break
        else:
            raise ValueError("Scénario 2 : aucune capacité de flotte suffisante")
    fleet = [{
        "idVehicule": META["veh_ids"][v],
        "immatriculation": DATA["vehicule"]["immatriculation"][v],
        "capacitePoids": cap_p[j],
        "capaciteVolume": cap_v[j],
        "poidsCharge": round(loads_p[j], 3),
        "volumeCharge": round(loads_v[j], 4),
        "commandeIds": [META["cmd_ids"][i] for i in assigns[j]],
    } for j, v in enumerate(dispo)]
    scen2 = {
        "description": ("20 premières CommandeClient au statut VALIDEE, livrées sur "
                        "Casablanca, compatibles avec la flotte mobilisée"),
        "commandes": [{
            "idCommande": META["cmd_ids"][i],
            "client": META["client_nom"][META["cmd_client"][i]],
            "adresseLivraison": META["cmd_addr"][i],
            "dateCommande": META["cmd_dt"][i].strftime("%Y-%m-%d %H:%M:%S"),
            "poidsKg": round(float(weights[i]), 3),
            "volumeM3": round(float(volumes[i]), 4),
        } for i in range(k)],
        "flotte": fleet,
        "totaux": {
            "poidsKg": round(sum(loads_p), 3),
            "volumeM3": round(sum(loads_v), 4),
            "capacitePoidsKg": round(sum(cap_p), 2),
            "capaciteVolumeM3": round(sum(cap_v), 2),
        },
    }

    # --- Scénario 3 : tension de trésorerie ----------------------------
    def inv(idx, cat):
        rows = []
        for i in idx:
            fdate = META["fact_date"][i]
            terms = (CFG["payment_terms"]["fournisseur_jours"] if cat == "fournisseur"
                     else CFG["payment_terms"]["client_jours"])
            echeance = pd.Timestamp(fdate) + pd.Timedelta(days=terms)
            rows.append({
                "idFacture": META["fact_ids"][i],
                "categorie": cat,
                "montant": round(float(META["fact_montant"][i]), 2),
                "dateFacture": fdate,
                "delaiPaiementJours": terms,
                "dateEcheance": echeance.strftime("%Y-%m-%d"),
                "joursRestants": int((echeance.normalize() - REF.normalize()).days),
            })
        return rows

    frn = inv(META["scen3_fourn_idx"], "fournisseur")
    cli = inv(META["scen3_client_idx"], "client")
    scen3 = {
        "description": ("10 factures fournisseurs exigibles à J+3 face à 15 grosses "
                        "factures clients encaissables à J+40"),
        "facturesFournisseur": frn,
        "facturesClient": cli,
        "synthese": {
            "sortiesJ3": round(sum(r["montant"] for r in frn), 2),
            "encaissementsJ40": round(sum(r["montant"] for r in cli), 2),
            "ecartTresorerie": round(sum(r["montant"] for r in frn)
                                     - sum(r["montant"] for r in cli), 2),
        },
    }

    # --- Scénario 4 : corpus RAG ---------------------------------------
    scen4 = {
        "description": "40 PDF multi-sections (contrats, procédures, bons de livraison, affacturage)",
        "penaliteRetard": f"{sc4['penalite_pourcent']} % après {sc4['penalite_heures']} h",
        "statutIndexation": sc4["statutIndexation"],
        "documents": META["docs"],
    }

    return {
        "projet": CFG["project"],
        "entreprise": CFG["company"]["nom"],
        "seed": SEED,
        "dateReference": CFG["reference_date"],
        "generePar": "src/generate_dataset.py",
        "avertissement": "UUID déterministes — données 100 % fictives",
        "scenario_1_rupture_stock": scen1,
        "scenario_2_tournee_vrp": scen2,
        "scenario_3_tension_tresorerie": scen3,
        "scenario_4_corpus_rag": scen4,
    }


# ---------------------------------------------------------------------------
# 9. Exports CSV et SQL
# ---------------------------------------------------------------------------
def sql_literal(value, sqltype: str) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    t = sqltype.upper()
    if t.startswith("NUMERIC"):
        m = re.search(r"\((\d+),(\d+)\)", t)
        scale = int(m.group(2)) if m else 2
        return f"{float(value):.{scale}f}"
    if t in ("INTEGER", "INT", "BIGINT"):
        return str(int(value))
    return "'" + str(value).replace("'", "''") + "'"


def export_csv():
    if CSV_DIR.exists():
        for f in CSV_DIR.glob("*.csv"):
            f.unlink()
    CSV_DIR.mkdir(parents=True, exist_ok=True)
    for table in COLUMNS:
        df = pd.DataFrame({c: DATA[table][c] for c in COLUMNS[table]},
                          columns=COLUMNS[table])
        df.to_csv(CSV_DIR / f"{table}.csv", index=False, encoding="utf-8",
                  lineterminator="\n")


def export_sql():
    SQL_DIR.mkdir(parents=True, exist_ok=True)
    out = SQL_DIR / "seed.sql"
    total = sum(len(DATA[t][COLUMNS[t][0]]) for t in COLUMNS)
    with out.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(
            "-- ===========================================================================\n"
            "-- SmartSupply AI — Atlas Distribution Logistics\n"
            f"-- Jeu de données synthétique {CFG['deliverable']} (100 % fictif)\n"
            f"-- Graine : {SEED} — Date de référence : {CFG['reference_date']}\n"
            f"-- {len(SCHEMA)} tables — {total} lignes\n"
            "-- Cible : PostgreSQL 14+ / Snowflake (types portables, UUID en VARCHAR(36))\n"
            "-- ===========================================================================\n\n")
        fh.write("-- 1. Suppression des objets existants (enfants d'abord)\n")
        for table, _ in reversed(SCHEMA):
            fh.write(f"DROP TABLE IF EXISTS {table} CASCADE;\n")
        fh.write("\n-- 2. Création des tables (clés primaires, unicité, nullabilité)\n")
        for table, cols in SCHEMA:
            defs = []
            for c in cols:
                line = f"  {c['name']} {c['type']}"
                if not c["nullable"]:
                    line += " NOT NULL"
                if c["pk"]:
                    line += " PRIMARY KEY"
                if c["unique"]:
                    line += " UNIQUE"
                defs.append(line)
            fh.write(f"CREATE TABLE {table} (\n" + ",\n".join(defs) + "\n);\n")

        fh.write("\n-- 3. Clés étrangères\n")
        for table, cols in SCHEMA:
            for c in cols:
                if c["fk"]:
                    pt, pc = c["fk"]
                    fh.write(f"ALTER TABLE {table} ADD CONSTRAINT fk_{table}_{c['name']} "
                             f"FOREIGN KEY ({c['name']}) REFERENCES {pt}({pc});\n")

        fh.write("\n-- 4. Données\nBEGIN;\n\n")
        for table, cols in SCHEMA:
            names = [c["name"] for c in cols]
            types = [c["type"] for c in cols]
            n = len(DATA[table][names[0]])
            header = f"INSERT INTO {table} ({', '.join(names)}) VALUES\n"
            batch = 500
            for start in range(0, n, batch):
                stop = min(start + batch, n)
                rows = []
                for i in range(start, stop):
                    vals = [sql_literal(DATA[table][nm][i], ty)
                            for nm, ty in zip(names, types)]
                    rows.append("(" + ", ".join(vals) + ")")
                fh.write(header + ",\n".join(rows) + ";\n")
            fh.write(f"-- {table} : {n} ligne(s)\n\n")
        fh.write("COMMIT;\n\n")
        fh.write(
            "-- 5. Index recommandés (à décommenter selon le SGBD cible)\n"
            "-- CREATE INDEX idx_cmd_client ON CommandeClient (idClient);\n"
            "-- CREATE INDEX idx_cmd_date ON CommandeClient (dateCommande);\n"
            "-- CREATE INDEX idx_ligne_cmd ON LigneCommandeClient (idCommande);\n"
            "-- CREATE INDEX idx_stock_prod ON Stock (idProduit, idEntrepot);\n"
            "-- CREATE INDEX idx_mvt_stock ON MouvementStock (idStock, dateMouvement);\n"
            "-- CREATE INDEX idx_exp_cmd ON Expedition (idCommande);\n"
            "-- CREATE INDEX idx_liv_exp ON Livraison (idExpedition);\n"
            "-- CREATE INDEX idx_fact_client ON Facture (idClient);\n")


# ---------------------------------------------------------------------------
# 10. Programme principal
# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    print("=" * 78)
    print(f"SmartSupply AI — {CFG['company']['nom']} — seed={SEED} "
          f"réf={CFG['reference_date']}")
    print("=" * 78)

    gen_references()
    gen_produits()
    gen_clients()
    gen_fournisseurs()
    gen_entrepots_stocks()
    gen_mouvements()
    gen_vehicules()
    gen_commandes_clients()
    gen_lignes_clients()
    gen_commandes_fournisseurs()
    gen_logistique()
    gen_factures()
    gen_paiements()
    gen_documents()

    for table in COLUMNS:
        sizes = {len(DATA[table][c]) for c in COLUMNS[table]}
        if len(sizes) != 1:
            raise ValueError(f"{table}: colonnes de tailles différentes {sizes}")
        expected = V[table]
        if sizes != {expected}:
            raise ValueError(f"{table}: {sizes.pop()} lignes générées, {expected} attendues")

    export_csv()
    export_sql()

    witness = build_witness()
    (DOCS_DIR / "witness_scenarios.json").write_text(
        json.dumps(witness, ensure_ascii=False, indent=2), encoding="utf-8")

    total = sum(len(DATA[t][COLUMNS[t][0]]) for t in COLUMNS)
    print(f"\n{len(COLUMNS)} tables — {total:,} lignes".replace(",", " "))
    print(f"CSV   : {CSV_DIR}")
    print(f"SQL   : {SQL_DIR / 'seed.sql'}")
    print(f"PDF   : {len(META['docs'])} fichiers dans {PDF_DIR}")
    print(f"Témoins: {DOCS_DIR / 'witness_scenarios.json'}")
    s1 = witness["scenario_1_rupture_stock"]
    print(f"  S1  : {[p['quantitePhysique'] for p in s1['produits']]} unités, "
          f"{s1['afflux']['nbCommandes']} commandes")
    s2 = witness["scenario_2_tournee_vrp"]["totaux"]
    print(f"  S2  : {s2['poidsKg']} kg / {s2['volumeM3']} m3 "
          f"(capacité {s2['capacitePoidsKg']} kg / {s2['capaciteVolumeM3']} m3)")
    s3 = witness["scenario_3_tension_tresorerie"]["synthese"]
    print(f"  S3  : sorties J+3 {s3['sortiesJ3']} MAD / "
          f"encaissements J+40 {s3['encaissementsJ40']} MAD")
    print(f"  S4  : {len(witness['scenario_4_corpus_rag']['documents'])} PDF, "
          f"statut {witness['scenario_4_corpus_rag']['statutIndexation']}")
    print(f"\nTerminé en {time.time() - t0:.1f} s")


if __name__ == "__main__":
    main()
