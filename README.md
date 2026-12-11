# SmartSupply AI — Jeu de données synthétique

**Entreprise pédagogique : Atlas Distribution Logistics (Maroc)**
**Livrable : Sprint 1 · G5**

Jeu de données relationnel **100 % fictif** et **reproductible** (graine `42`) construit à
partir du dictionnaire de données `docs/SmartSupply_AI_Dictionnaire_de_donnees_1.pdf`
et du diagramme de classes `docs/Diagramme_de_classe_smartSupply_AI.drawio`.

| Indicateur | Valeur |
|---|---|
| Tables | **31** |
| Lignes générées | **176 200** |
| Commandes clients | 18 500 (55 500 lignes) |
| Commandes fournisseurs | 1 500 (4 500 lignes) |
| Expéditions / livraisons / événements | 15 000 / 15 000 / 45 000 |
| Factures / paiements simulés | 5 000 / 3 |
| Documents PDF (corpus RAG) | 40 |
| Contrôles qualité | **196 / 196 — 100 % PASS** |

---

## 1. Arborescence

```
ssai-dataset-g5/
├── config.json                 # graine, entrepôts, volumes §10, scénarios
├── requirements.txt            # pandas, numpy, Faker, reportlab
├── README.md
├── src/
│   ├── __init__.py
│   ├── generate_dataset.py     # génère CSV + SQL + PDF + témoins
│   └── validate_dataset.py     # 196 contrôles -> docs/rapport_controle.md
├── docs/
│   ├── rapport_controle.md             # rapport d'audit (100 % PASS)
│   ├── notice_reproduction.md          # installation, exécution, écarts
│   ├── witness_scenarios.json          # UUID exacts des 4 scénarios
│   ├── SmartSupply_AI_Dictionnaire_de_donnees_1.pdf   # référence
│   └── Diagramme_de_classe_smartSupply_AI.drawio      # référence
└── output/
    ├── csv/                    # 31 fichiers CSV (UTF-8, séparateur ,)
    ├── sql/seed.sql            # DDL + INSERT (PostgreSQL 14+ / Snowflake)
    └── pdfs/                   # 40 PDF multi-sections
```

## 2. Installation et exécution

```bash
# 1. Environnement (Python 3.10+)
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# 2. Dépendances
pip install -r requirements.txt

# 3. Génération (≈ 5 s)
python src/generate_dataset.py

# 4. Contrôle qualité
python src/validate_dataset.py
```

`validate_dataset.py` renvoie le code `0` lorsque les 196 contrôles sont au statut PASS
et réécrit `docs/rapport_controle.md`.

## 3. Contenu par domaine

| Domaine | Tables | Lignes |
|---|---|---:|
| Référentiel | `Role`, `Utilisateur`, 7 tables de rôles, `categorieProduit`, `Produit`, `client`, `Fournisseur`, `Entrepot`, `vehicule` | 1 657 |
| Stocks | `Stock`, `MouvementStock` | 14 500 |
| Ventes | `CommandeClient`, `LigneCommandeClient` | 74 000 |
| Achats | `commandeFournisseur`, `ligneCommandeFournisseur` | 6 000 |
| Logistique | `Expedition`, `Livraison`, `evenementLivraison` | 75 000 |
| Finance | `Facture`, `PaiementSimule` | 5 003 |
| Documents / RAG | `DocumentPDF` + 4 tables vides (SSAI-55) | 40 |

Les volumes cibles sont centralisés dans `config.json ➜ volumes` et contrôlés un à un.

## 4. Scénarios témoins

Les UUID exacts (produits, stocks, commandes, factures, véhicules, documents) sont
écrits dans **`docs/witness_scenarios.json`**.

| # | Scénario | Données de référence |
|---|---|---|
| 1 | **Rupture de stock** | `ADL-PRD-0001/0002/0003` : 8, 10 et 6 unités à Casablanca ; 60 commandes récentes (180 lignes, 2 649 unités) |
| 2 | **Tournée VRP** | 20 premières `CommandeClient` au statut `VALIDEE` à Casablanca — 10 281 kg / 53,4 m³ pour 30 000 kg / 123 m³ de flotte (3 véhicules : 19 t, 7,5 t, 3,5 t) |
| 3 | **Tension de trésorerie** | 10 factures fournisseurs (2 104 542,05 MAD) exigibles le 2026-12-13 (J+3) vs 15 factures clients (6 111 097,71 MAD) au 2027-01-19 (J+40) |
| 4 | **Corpus RAG** | 40 PDF de 2 pages (10 contrats fournisseurs, 10 procédures entrepôt, 10 bons de livraison, 10 contrats d'affacturage), statut `EN_ATTENTE` |

## 5. Qualité et conformité

`docs/rapport_controle.md` détaille les 196 contrôles :

- volumes vs cibles §10 (33 contrôles) ;
- unicité et non-nullité des 31 clés primaires ;
- **0 FK orpheline** sur 43 relations ;
- nullabilité du dictionnaire (31 tables) ;
- contrainte `UNIQUE` sur `PaiementSimule.idResponsableFinancier` ;
- chronologie des dates (commande → expédition → livraison → facture → paiement) ;
- positivité des quantités et montants ;
- cardinalités UML et héritage des 7 rôles ;
- scénarios 1 à 4 et absence de données personnelles/bancaires réelles.

## 6. Configuration

Tout est piloté par `config.json` :

```json
{
  "seed": 42,
  "reference_date": "2026-12-10",
  "warehouses": ["Casablanca", "Tanger", "Salé", "Marrakech", "Fès"],
  "volumes": { "Produit": 500, "client": 1000, "...": "..." }
}
```

Modifier `seed` change l'intégralité des données ; modifier `reference_date` décale
toutes les dates. Les UUID restent déterministes (`uuid5`) : deux exécutions avec la
même configuration produisent des fichiers identiques.

## 7. Données 100 % fictives

Aucun nom, CIN, adresse, plaque d'immatriculation, e-mail ou coordonnée bancaire réel.
Les e-mails utilisent le domaine réservé RFC 2606 `atlas-logistics.example`, les CIN
sont synthétiques (`AB123456`), les plaques suivent le format `12345-A-6` et les mots
de passe sont des hachages factices (`$2b$12$…`).

## 8. Documentation

- **`docs/notice_reproduction.md`** — installation détaillée, paramétrage, reproductibilité,
  écarts de schéma assumés, requêtes de vérification.
- **`docs/rapport_controle.md`** — audit complet, table par table.

## 9. Compatibilité

`output/sql/seed.sql` est validé syntaxiquement pour **PostgreSQL 14+** et **Snowflake**
(types portables, UUID stockés en `VARCHAR(36)`, contraintes déclarées par `ALTER TABLE`).
Les CSV sont encodés en UTF-8 avec séparateur virgule.
