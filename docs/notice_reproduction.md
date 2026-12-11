# Notice de reproduction — jeu de données SmartSupply AI

**Entreprise pédagogique : Atlas Distribution Logistics (Maroc)**
**Livrable : Sprint 1 · G5 — jeu de données synthétique**

Cette notice décrit l'installation, l'exécution, le paramétrage et les choix de
modélisation du générateur. Elle permet de reproduire **à l'identique** les 31 tables,
le script SQL et les 40 PDF livrés.

---

## 1. Objet et périmètre

Le jeu de données couvre le domaine d'une société de distribution multi-entrepôts :

| Domaine | Tables |
|---|---|
| Utilisateurs et rôles | `Role`, `Utilisateur`, `Administrateur`, `Directeur`, `ResponsableLogistique`, `ResponsableFinancier`, `ResponsableStocks`, `ResponsableAchats`, `ResponsableCommercial` |
| Catalogue | `categorieProduit`, `Produit` |
| Tiers | `client`, `Fournisseur` |
| Ventes | `CommandeClient`, `LigneCommandeClient` |
| Achats | `commandeFournisseur`, `ligneCommandeFournisseur` |
| Stocks | `Entrepot`, `Stock`, `MouvementStock` |
| Logistique | `vehicule`, `Expedition`, `Livraison`, `evenementLivraison` |
| Finance | `Facture`, `PaiementSimule` |
| Documents / RAG | `DocumentPDF`, `PassageDocument`, `questionDocumentaire`, `reponseRAG`, `Citation` |

Total : **31 tables — 176 200 lignes**, 40 PDF, 1 script `seed.sql`.

## 2. Prérequis

- **Python 3.10 ou supérieur** (testé avec Python 3.15).
- Les paquets `pandas`, `numpy`, `Faker`, `reportlab` (voir `requirements.txt`).
- Aucun accès réseau, aucune base de données n'est nécessaire pour générer les fichiers.
- Un SGBD PostgreSQL 14+ ou Snowflake uniquement pour **rejouer** `seed.sql`.

| Paquet | Version épinglée |
|---|---|
| pandas | 3.1.2 |
| numpy | 2.5.5 |
| Faker | 40.69.0 |
| reportlab | 5.1.3 |

## 3. Installation

```bash
cd ssai-dataset-g5

python -m venv .venv
# Windows (PowerShell)
.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 4. Exécution

```bash
# Étape 1 — génération (écrase output/csv, output/sql et output/pdfs)
python src/generate_dataset.py

# Étape 2 — contrôle qualité (écrit docs/rapport_controle.md)
python src/validate_dataset.py
```

Durée observée : **≈ 5 secondes** pour la génération, **≈ 10 secondes** pour les
196 contrôles. Le validateur renvoie le code de sortie `0` si tous les contrôles
sont au statut PASS, `1` sinon.

### Sorties produites

| Chemin | Contenu | Taille indicative |
|---|---|---|
| `output/csv/` | 31 fichiers CSV UTF-8, séparateur `,`, première ligne = en-têtes | ≈ 28 Mo |
| `output/sql/seed.sql` | `DROP`, `CREATE TABLE`, `ALTER TABLE … FOREIGN KEY`, `INSERT`, `COMMIT` | ≈ 31 Mo |
| `output/pdfs/` | 40 PDF de 2 pages, noms `SC4_<type>_<nn>.pdf` | ≈ 5 Ko / fichier |
| `docs/witness_scenarios.json` | UUID exacts des 4 scénarios témoins | ≈ 35 Ko |
| `docs/rapport_controle.md` | rapport d'audit Markdown | ≈ 23 Ko |

Les tables vides (`PassageDocument`, `questionDocumentaire`, `reponseRAG`, `Citation`)
produisent des CSV **avec en-têtes et sans ligne** : c'est volontaire (traitement
ultérieur SSAI-55).

## 5. Reproductibilité

| Mécanisme | Détail |
|---|---|
| Graine | `config.json ➜ seed = 42` ; `numpy.random.default_rng(42)` et `Faker.seed(42)` |
| UUID | déterministes : `uuid5(namespace, "<table>:<index>")` |
| Horloge | `config.json ➜ reference_date = 2026-12-10` ; aucune date système n'est utilisée |
| Ordre | les tables sont générées et exportées dans un ordre fixe (parents avant enfants) |

Deux exécutions avec la même configuration produisent des fichiers **identiques
octet pour octet**. Pour obtenir une autre variante :

1. changer `seed` (toutes les valeurs changent, les volumes et scénarios sont conservés) ;
2. changer `reference_date` pour décaler l'ensemble des dates ;
3. ajuster `volumes` pour les volumes cibles.

Aucun horodatage de génération n'est écrit dans les fichiers, ce qui garantit la
comparabilité (diff) entre deux exécutions.

## 6. Pipeline de génération

```
config.json
   │
   ├─ 1. référentiels      Role → Utilisateur → 7 sous-classes
   ├─ 2. catalogue         categorieProduit → Produit (500)
   ├─ 3. tiers             client (1 000) → Fournisseur (50)
   ├─ 4. logistique        Entrepot (5) → Stock (2 500) → MouvementStock (12 000)
   ├─ 5. flotte            vehicule (30)
   ├─ 6. ventes            CommandeClient (18 500) → LigneCommandeClient (55 500)
   ├─ 7. achats            commandeFournisseur (1 500) → lignes (4 500)
   ├─ 8. transport         Expedition (15 000) → Livraison (15 000) → evenementLivraison (45 000)
   ├─ 9. finance           Facture (5 000) → PaiementSimule (3)
   └─ 10. documents        DocumentPDF (40) + 40 PDF + 4 tables vides
                │
                ▼
     export CSV (31) → export SQL (DDL + INSERT) → witness_scenarios.json
```

Règles structurantes appliquées :

- identifiants UUID générés en `uuid5` (reproductibles) ;
- toutes les dates sont antérieures ou égales à `reference_date` ;
- chaque commande possède **exactement 3 lignes** (55 500 = 18 500 × 3, 4 500 = 1 500 × 3) ;
- chaque expédition possède **1 livraison**, chaque livraison **3 événements**
  (`PLANIFIEE` → `EN_COURS` → statut final) ;
- les 3 paiements simulés portent sur 3 responsables financiers **distincts** ;
- 40 documents `DocumentPDF` en `EN_ATTENTE` avec `dateIndexation = NULL`.

## 7. Paramétrage (`config.json`)

| Clé | Rôle |
|---|---|
| `seed` | graine unique de tout le jeu de données |
| `reference_date` | date « du jour » du jeu de données (2026-12-10) |
| `history_days` | profondeur historique (180 jours) |
| `company` | raison sociale, devise, domaine e-mail fictif |
| `warehouses` | les 5 entrepôts (Casablanca, Tanger, Salé, Marrakech, Fès) avec capacité |
| `roles` | les 7 rôles et leur libellé |
| `payment_terms` | 30 jours fournisseurs / 60 jours clients |
| `volumes` | volumes cibles §10 pour les 31 tables |
| `splits.Facture` | 4 200 factures clients + 800 fournisseurs |
| `scenario_1_stockout` … `scenario_4_rag` | seuils et paramètres des témoins |

## 8. Schéma relationnel extrait du dictionnaire

Le dictionnaire de données fournit 31 classes. Les clés primaires sont des UUID
(`VARCHAR(36)`), sauf `Role.id_role` (entier). Les cardinalités proviennent de la
section « Associations et cardinalités ».

| Table | Col. | Clé primaire | Clés étrangères | Cardinalité |
|---|---:|---|---|---|
| `Role` | 4 | `id_role` | — | 1..1 — 0..* Utilisateur |
| `Utilisateur` | 11 | `utilisateurID` | id_role → Role.id_role | 1..1 — 0..1 sous-classe |
| `Administrateur` | 1 | `utilisateurID` | utilisateurID → Utilisateur.utilisateurID | héritage 1..1 |
| `Directeur` | 1 | `utilisateurID` | utilisateurID → Utilisateur.utilisateurID | héritage 1..1 |
| `ResponsableLogistique` | 1 | `utilisateurID` | utilisateurID → Utilisateur.utilisateurID | héritage 1..1 |
| `ResponsableFinancier` | 1 | `utilisateurID` | utilisateurID → Utilisateur.utilisateurID | héritage 1..1 |
| `ResponsableStocks` | 1 | `utilisateurID` | utilisateurID → Utilisateur.utilisateurID | héritage 1..1 |
| `ResponsableAchats` | 1 | `utilisateurID` | utilisateurID → Utilisateur.utilisateurID | héritage 1..1 |
| `ResponsableCommercial` | 1 | `utilisateurID` | utilisateurID → Utilisateur.utilisateurID | héritage 1..1 |
| `categorieProduit` | 2 | `idCategorie` | — | 1..1 — 0..* Produit |
| `Produit` | 9 | `idProduit` | idCategorie → categorieProduit.idCategorie | 1..1 — 0..* lignes / stock |
| `client` | 6 | `idClient` | idResponsableCommercial → ResponsableCommercial.utilisateurID | 1..1 — 0..* CommandeClient |
| `CommandeClient` | 6 | `idCommande` | idClient → client.idClient<br>idResponsableCommercial → ResponsableCommercial.utilisateurID | 1..1 — 1..* LigneCommandeClient |
| `LigneCommandeClient` | 5 | `idLigneClient` | idCommande → CommandeClient.idCommande<br>idProduit → Produit.idProduit | 0..* — 1..1 |
| `Entrepot` | 6 | `idEntrepot` | — | 1..1 — 0..* Stock / Expedition |
| `Stock` | 6 | `idStock` | idProduit → Produit.idProduit<br>idEntrepot → Entrepot.idEntrepot | 1..1 — 0..* MouvementStock |
| `MouvementStock` | 7 | `idMvmStock` | idStock → Stock.idStock<br>idResponsableStocks → ResponsableStocks.utilisateurID | 0..* — 1..1 |
| `vehicule` | 6 | `idVehicule` | — | 0..1 — 0..* Livraison |
| `Expedition` | 6 | `idExpedition` | idCommande → CommandeClient.idCommande<br>idEntrepot → Entrepot.idEntrepot<br>idResponsableLogistique → ResponsableLogistique.utilisateurID | 1..1 — 0..* Livraison |
| `Livraison` | 8 | `idLivraison` | idExpedition → Expedition.idExpedition<br>idVehicule → vehicule.idVehicule<br>idResponsableLogistique → ResponsableLogistique.utilisateurID | 1..1 — 0..* evenementLivraison |
| `evenementLivraison` | 6 | `idevenement` | idLivraison → Livraison.idLivraison<br>idResponsableLogistique → ResponsableLogistique.utilisateurID | 0..* — 1..1 |
| `Facture` | 9 | `idFacture` | idFournisseur → Fournisseur.idFournisseur<br>idClient → client.idClient<br>idCommande → CommandeClient.idCommande<br>idCmdFournisseur → commandeFournisseur.idCmdFournisseur<br>idResponsableFinancier → ResponsableFinancier.utilisateurID | 1..1 — 0..* PaiementSimule |
| `PaiementSimule` | 6 | `idPaiementSI` | idFacture → Facture.idFacture<br>idResponsableFinancier → ResponsableFinancier.utilisateurID | 0..* — 1..1 (UNIQUE) |
| `DocumentPDF` | 8 | `id` | — | 1..1 — 0..* PassageDocument |
| `PassageDocument` | 6 | `idPassage` | idDocumentPDF → DocumentPDF.id | 0..* — 1..1 |
| `questionDocumentaire` | 4 | `idQuestion` | utilisateurID → Utilisateur.utilisateurID | 1..1 — 0..* reponseRAG |
| `reponseRAG` | 5 | `idReponse` | idQuestion → questionDocumentaire.idQuestion | 1..1 — 0..* Citation |
| `Citation` | 5 | `idCitation` | idReponse → reponseRAG.idReponse<br>idPassage → PassageDocument.idPassage | 0..* — 1..1 |
| `Fournisseur` | 7 | `idFournisseur` | idResponsableAchats → ResponsableAchats.utilisateurID | 1..1 — 0..* commandeFournisseur |
| `commandeFournisseur` | 7 | `idCmdFournisseur` | idFournisseur → Fournisseur.idFournisseur<br>idResponsableAchats → ResponsableAchats.utilisateurID | 1..1 — 1..* ligneCommandeFournisseur |
| `ligneCommandeFournisseur` | 5 | `idLigneCMD` | idCmdFournisseur → commandeFournisseur.idCmdFournisseur<br>idProduit → Produit.idProduit | 0..* — 1..1 |

Le détail colonne par colonne (type, nullabilité) est dans le `CREATE TABLE` de
`output/sql/seed.sql`, qui reprend la fiche du dictionnaire : `NOT NULL` pour
« Obligatoire », absence de contrainte pour « NULL autorisé ».

## 9. Écarts de schéma et choix assumés

| # | Sujet | Écart / choix | Justification |
|---|---|---|---|
| 1 | `PaiementSimule.idResponsableFinancier` | Contrainte **UNIQUE** respectée : **3 paiements** pour 3 responsables financiers, et non 5 000 | Le dictionnaire indique « FK, UNIQUE » et une cardinalité 1..1 : un responsable ne peut porter qu'un paiement. Le volume de paiements est donc borné par l'effectif financier. |
| 2 | `LigneCommandeClient` | Ajout des colonnes `quantite` et `prixUnitaire` | Absentes de la fiche du dictionnaire mais indispensables aux méthodes `ajouterLigne` / `calculerMontant` et au calcul des totaux de commande. |
| 3 | `Facture` | Pas de colonne `dateEcheance` | L'échéance est dérivée : `date + 30 jours` (fournisseur) ou `date + 60 jours` (client), conformément à `payment_terms`. Le scénario 3 cale les dates de facture sur cette règle. |
| 4 | UUID | Stockés en `VARCHAR(36)` | PostgreSQL et Snowflake ne partagent pas de type UUID natif ; le texte est portable et lisible en CSV. |
| 5 | Volumes non fixés par §10 | `MouvementStock = 12 000`, `evenementLivraison = 45 000` | Le cahier des charges ne précise pas ces volumes ; ils sont cohérents (12 000 mouvements pour 2 500 stocks ; 3 événements par livraison). |
| 6 | Lignes de commande | Exactement **3 lignes** par commande | Permet d'atteindre exactement 55 500 et 4 500 lignes tout en respectant la cardinalité 1..*. |
| 7 | Statuts de livraison | `PLANIFIEE` → `EN_COURS` → `LIVREE` / `ECHEC` / `EN_RETARD` | Chaîne de 3 événements garantissant l'historique complet et la cohérence du statut final. |
| 8 | Factures fournisseurs du scénario 3 | Sélection dans la gamme médiane des montants | Garde des créances clients (6,1 M MAD) supérieures aux sorties fournisseurs (2,1 M MAD), ce qui rend le décalage de trésorerie lisible. |
| 9 | `DocumentPDF.emplacement` | Chemin relatif `output/pdfs/<fichier>.pdf` | Portable entre machines et vérifiable par le validateur. |
| 10 | Tables RAG | `PassageDocument`, `questionDocumentaire`, `reponseRAG`, `Citation` vides | Découpage/indexation prévus par le ticket SSAI-55 ; les CSV sont livrés avec en-têtes. |

## 10. Résultats de référence (baseline)

Les valeurs ci-dessous correspondent à `seed = 42` et `reference_date = 2026-12-10`.
Elles sont vérifiées automatiquement par `validate_dataset.py` (section « Scénarios témoins »).

### Scénario 1 — Risque de rupture de stock

| Référence | Libellé | Stock Casablanca | Seuil | Ventes 7 j |
|---|---|---:|---:|---:|
| ADL-PRD-0001 | Pack eau minérale 6 × 1,5 L | 8 | 120 | 936 |
| ADL-PRD-0002 | Boisson énergisante 250 ml (pack 24) | 10 | 120 | 892 |
| ADL-PRD-0003 | Jus d'orange 1 L (pack 12) | 6 | 120 | 821 |

Afflux : **60 commandes** au statut `VALIDEE`, **180 lignes**, **2 649 unités**,
toutes datées entre le 2026-12-04 et le 2026-12-09 (fenêtre de 7 jours).
Les `idStock` et `idCommande` exacts sont dans
`witness_scenarios.json ➜ scenario_1_rupture_stock`.

### Scénario 2 — Tournée VRP

20 commandes `VALIDEE` livrées à Casablanca, **10 281 kg / 53,4 m³**, réparties sur
3 véhicules de la flotte :

| Véhicule | Capacité | Commandes | Charge |
|---|---|---|---:|
| 10022-C-2 | 19 000 kg / 60 m³ | 8 | 4 188 kg / 21,5 m³ |
| 10010-B-0 | 7 500 kg / 45 m³ | 7 | 3 394 kg / 16,7 m³ |
| 10000-A-0 | 3 500 kg / 18 m³ | 5 | 2 698 kg / 15,3 m³ |

### Scénario 3 — Tension de trésorerie

| Flux | Nombre | Montant total | Échéance |
|---|---:|---:|---|
| Sorties fournisseurs | 10 | 2 104 542,05 MAD | 2026-12-13 (J+3) |
| Encaissements clients | 15 | 6 111 097,71 MAD | 2027-01-19 (J+40) |
| **Besoin de financement immédiat** | | **2 104 542,05 MAD** | |

Les 10 factures fournisseurs ne figurent pas dans `PaiementSimule` (non réglées).

### Scénario 4 — Corpus documentaire RAG

| Type | Fichiers | Pages |
|---|---:|---:|
| Contrats fournisseurs (pénalité 1,5 % / 48 h) | 10 | 2 |
| Procédures entrepôt | 10 | 2 |
| Bons de livraison | 10 | 2 |
| Contrats d'affacturage | 10 | 2 |
| **Total** | **40** | |

Tous les documents sont en `statutIndexation = EN_ATTENTE` avec `dateIndexation = NULL`.

## 11. Vérifications manuelles

```sql
-- Volumes
SELECT 'CommandeClient' AS t, COUNT(*) FROM CommandeClient
UNION ALL SELECT 'LigneCommandeClient', COUNT(*) FROM LigneCommandeClient
UNION ALL SELECT 'Facture', COUNT(*) FROM Facture;

-- Scénario 1 : stock des 3 références à Casablanca
SELECT p.reference, s.quantitePhysique
FROM Stock s
JOIN Produit p ON p.idProduit = s.idProduit
JOIN Entrepot e ON e.idEntrepot = s.idEntrepot
WHERE p.reference IN ('ADL-PRD-0001','ADL-PRD-0002','ADL-PRD-0003')
  AND e.nom LIKE '%Casablanca%';

-- Contrainte UNIQUE du dictionnaire
SELECT idResponsableFinancier, COUNT(*)
FROM PaiementSimule GROUP BY idResponsableFinancier HAVING COUNT(*) > 1;  -- 0 ligne

-- Chronologie des expéditions
SELECT COUNT(*)
FROM Expedition x JOIN CommandeClient c ON c.idCommande = x.idCommande
WHERE x.dateCreation < c.dateCommande;  -- 0
```

Équivalents CSV (pandas) :

```python
import pandas as pd
cc = pd.read_csv("output/csv/CommandeClient.csv", dtype=str, keep_default_na=False)
print(cc.statut.value_counts())
print(cc.head(20)[["statut", "adresseLivraison"]])
```

## 12. Dépannage

| Symptôme | Cause probable | Solution |
|---|---|---|
| `ModuleNotFoundError: pandas` | dépendances non installées | `pip install -r requirements.txt` |
| Accents mal affichés dans un terminal Windows | page de code console | `chcp 65001` ou utiliser PowerShell 7 |
| `FileNotFoundError: config.json` | exécution hors du dossier projet | lancer depuis `ssai-dataset-g5/` |
| Volumes différents de §10 | `config.json ➜ volumes` modifié | restaurer les valeurs du livrable |
| Validation en échec | `output/` partiellement supprimé | relancer `generate_dataset.py` puis le validateur |
| PDF absents | exécution interrompue | relancer la génération (les 40 PDF sont recréés) |

## 13. Régénération complète

```bash
# Windows PowerShell
Remove-Item output/csv/*, output/sql/*, output/pdfs/* -ErrorAction SilentlyContinue
python src/generate_dataset.py
python src/validate_dataset.py
```

Attendu : `196/196 contrôles réussis — taux 100.00 % — 100% PASS`.
