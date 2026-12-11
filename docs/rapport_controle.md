# Rapport de contrôle qualité — Jeu de données synthétique SmartSupply AI

| | |
|---|---|
| **Entreprise** | Atlas Distribution Logistics (Maroc) |
| **Livrable** | SmartSupply AI — Synthetic Dataset — Sprint 1 · G5 |
| **Graine (seed)** | 42 |
| **Date de référence** | 2026-12-10 |
| **Sources** | `SmartSupply_AI_Dictionnaire_de_donnees_1.pdf`, `Diagramme_de_classe_smartSupply_AI.drawio` |
| **Contrôles exécutés** | 196 |
| **Contrôles réussis** | 196 |
| **Taux de conformité** | 100.00 % |
| **Verdict** | **100% PASS** |

> **100% PASS** — aucun écart détecté sur les 196 contrôles. Le jeu de données est reproductible et conforme au dictionnaire de données.

## 1. Volumes générés vs cibles §10

| Table | Cible §10 | Généré | Écart | Résultat |
|---|---:|---:|---:|---|
| `Role` | 7 | 7 | +0 | PASS |
| `Utilisateur` | 25 | 25 | +0 | PASS |
| `Administrateur` | 1 | 1 | +0 | PASS |
| `Directeur` | 2 | 2 | +0 | PASS |
| `ResponsableLogistique` | 4 | 4 | +0 | PASS |
| `ResponsableFinancier` | 3 | 3 | +0 | PASS |
| `ResponsableStocks` | 5 | 5 | +0 | PASS |
| `ResponsableAchats` | 4 | 4 | +0 | PASS |
| `ResponsableCommercial` | 6 | 6 | +0 | PASS |
| `categorieProduit` | 15 | 15 | +0 | PASS |
| `Produit` | 500 | 500 | +0 | PASS |
| `client` | 1000 | 1000 | +0 | PASS |
| `Fournisseur` | 50 | 50 | +0 | PASS |
| `Entrepot` | 5 | 5 | +0 | PASS |
| `Stock` | 2500 | 2500 | +0 | PASS |
| `MouvementStock` | 12000 | 12000 | +0 | PASS |
| `vehicule` | 30 | 30 | +0 | PASS |
| `CommandeClient` | 18500 | 18500 | +0 | PASS |
| `commandeFournisseur` | 1500 | 1500 | +0 | PASS |
| `LigneCommandeClient` | 55500 | 55500 | +0 | PASS |
| `ligneCommandeFournisseur` | 4500 | 4500 | +0 | PASS |
| `Expedition` | 15000 | 15000 | +0 | PASS |
| `Livraison` | 15000 | 15000 | +0 | PASS |
| `evenementLivraison` | 45000 | 45000 | +0 | PASS |
| `Facture` | 5000 | 5000 | +0 | PASS |
| `PaiementSimule` | 3 | 3 | +0 | PASS |
| `DocumentPDF` | 40 | 40 | +0 | PASS |
| `PassageDocument` | 0 | 0 | +0 | PASS |
| `questionDocumentaire` | 0 | 0 | +0 | PASS |
| `reponseRAG` | 0 | 0 | +0 | PASS |
| `Citation` | 0 | 0 | +0 | PASS |
| `Facture.client` | 4200 | 4200 | +0 | PASS |
| `Facture.fournisseur` | 800 | 800 | +0 | PASS |
| **TOTAL** | | **176 200** | | |

## 2. Artefacts

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| ART-01 | 31 fichiers CSV présents | **PASS** | 31 fichiers dans output/csv |
| ART-02 | Script SQL seed.sql généré | **PASS** | 31.3 Mo |
| ART-03 | 40 fichiers PDF présents | **PASS** | 40 PDF dans output/pdfs |
| ART-04 | Fichier de témoins JSON présent | **PASS** | docs/witness_scenarios.json |

## 3. Clés primaires

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| PK-Role | Role.id_role unique et non NULL | **PASS** | 7 valeurs | doublons : 0 | NULL : 0 |
| PK-Utilisateur | Utilisateur.utilisateurID unique et non NULL | **PASS** | 25 valeurs | doublons : 0 | NULL : 0 |
| PK-Administrateur | Administrateur.utilisateurID unique et non NULL | **PASS** | 1 valeurs | doublons : 0 | NULL : 0 |
| PK-Directeur | Directeur.utilisateurID unique et non NULL | **PASS** | 2 valeurs | doublons : 0 | NULL : 0 |
| PK-ResponsableLogistique | ResponsableLogistique.utilisateurID unique et non NULL | **PASS** | 4 valeurs | doublons : 0 | NULL : 0 |
| PK-ResponsableFinancier | ResponsableFinancier.utilisateurID unique et non NULL | **PASS** | 3 valeurs | doublons : 0 | NULL : 0 |
| PK-ResponsableStocks | ResponsableStocks.utilisateurID unique et non NULL | **PASS** | 5 valeurs | doublons : 0 | NULL : 0 |
| PK-ResponsableAchats | ResponsableAchats.utilisateurID unique et non NULL | **PASS** | 4 valeurs | doublons : 0 | NULL : 0 |
| PK-ResponsableCommercial | ResponsableCommercial.utilisateurID unique et non NULL | **PASS** | 6 valeurs | doublons : 0 | NULL : 0 |
| PK-categorieProduit | categorieProduit.idCategorie unique et non NULL | **PASS** | 15 valeurs | doublons : 0 | NULL : 0 |
| PK-Produit | Produit.idProduit unique et non NULL | **PASS** | 500 valeurs | doublons : 0 | NULL : 0 |
| PK-client | client.idClient unique et non NULL | **PASS** | 1000 valeurs | doublons : 0 | NULL : 0 |
| PK-CommandeClient | CommandeClient.idCommande unique et non NULL | **PASS** | 18500 valeurs | doublons : 0 | NULL : 0 |
| PK-LigneCommandeClient | LigneCommandeClient.idLigneClient unique et non NULL | **PASS** | 55500 valeurs | doublons : 0 | NULL : 0 |
| PK-Entrepot | Entrepot.idEntrepot unique et non NULL | **PASS** | 5 valeurs | doublons : 0 | NULL : 0 |
| PK-Stock | Stock.idStock unique et non NULL | **PASS** | 2500 valeurs | doublons : 0 | NULL : 0 |
| PK-MouvementStock | MouvementStock.idMvmStock unique et non NULL | **PASS** | 12000 valeurs | doublons : 0 | NULL : 0 |
| PK-vehicule | vehicule.idVehicule unique et non NULL | **PASS** | 30 valeurs | doublons : 0 | NULL : 0 |
| PK-Expedition | Expedition.idExpedition unique et non NULL | **PASS** | 15000 valeurs | doublons : 0 | NULL : 0 |
| PK-Livraison | Livraison.idLivraison unique et non NULL | **PASS** | 15000 valeurs | doublons : 0 | NULL : 0 |
| PK-evenementLivraison | evenementLivraison.idevenement unique et non NULL | **PASS** | 45000 valeurs | doublons : 0 | NULL : 0 |
| PK-Facture | Facture.idFacture unique et non NULL | **PASS** | 5000 valeurs | doublons : 0 | NULL : 0 |
| PK-PaiementSimule | PaiementSimule.idPaiementSI unique et non NULL | **PASS** | 3 valeurs | doublons : 0 | NULL : 0 |
| PK-DocumentPDF | DocumentPDF.id unique et non NULL | **PASS** | 40 valeurs | doublons : 0 | NULL : 0 |
| PK-PassageDocument | PassageDocument.idPassage unique et non NULL | **PASS** | 0 valeurs | doublons : 0 | NULL : 0 |
| PK-questionDocumentaire | questionDocumentaire.idQuestion unique et non NULL | **PASS** | 0 valeurs | doublons : 0 | NULL : 0 |
| PK-reponseRAG | reponseRAG.idReponse unique et non NULL | **PASS** | 0 valeurs | doublons : 0 | NULL : 0 |
| PK-Citation | Citation.idCitation unique et non NULL | **PASS** | 0 valeurs | doublons : 0 | NULL : 0 |
| PK-Fournisseur | Fournisseur.idFournisseur unique et non NULL | **PASS** | 50 valeurs | doublons : 0 | NULL : 0 |
| PK-commandeFournisseur | commandeFournisseur.idCmdFournisseur unique et non NULL | **PASS** | 1500 valeurs | doublons : 0 | NULL : 0 |
| PK-ligneCommandeFournisseur | ligneCommandeFournisseur.idLigneCMD unique et non NULL | **PASS** | 4500 valeurs | doublons : 0 | NULL : 0 |

## 4. Intégrité référentielle

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| FK-Utilisateur.id_role | Utilisateur.id_role -> Role.id_role | **PASS** | 25 valeurs non NULL | orphelins : 0 |
| FK-Administrateur.utilisateurID | Administrateur.utilisateurID -> Utilisateur.utilisateurID | **PASS** | 1 valeurs non NULL | orphelins : 0 |
| FK-Directeur.utilisateurID | Directeur.utilisateurID -> Utilisateur.utilisateurID | **PASS** | 2 valeurs non NULL | orphelins : 0 |
| FK-ResponsableLogistique.utilisateurID | ResponsableLogistique.utilisateurID -> Utilisateur.utilisateurID | **PASS** | 4 valeurs non NULL | orphelins : 0 |
| FK-ResponsableFinancier.utilisateurID | ResponsableFinancier.utilisateurID -> Utilisateur.utilisateurID | **PASS** | 3 valeurs non NULL | orphelins : 0 |
| FK-ResponsableStocks.utilisateurID | ResponsableStocks.utilisateurID -> Utilisateur.utilisateurID | **PASS** | 5 valeurs non NULL | orphelins : 0 |
| FK-ResponsableAchats.utilisateurID | ResponsableAchats.utilisateurID -> Utilisateur.utilisateurID | **PASS** | 4 valeurs non NULL | orphelins : 0 |
| FK-ResponsableCommercial.utilisateurID | ResponsableCommercial.utilisateurID -> Utilisateur.utilisateurID | **PASS** | 6 valeurs non NULL | orphelins : 0 |
| FK-Produit.idCategorie | Produit.idCategorie -> categorieProduit.idCategorie | **PASS** | 500 valeurs non NULL | orphelins : 0 |
| FK-client.idResponsableCommercial | client.idResponsableCommercial -> ResponsableCommercial.utilisateurID | **PASS** | 1000 valeurs non NULL | orphelins : 0 |
| FK-CommandeClient.idClient | CommandeClient.idClient -> client.idClient | **PASS** | 18500 valeurs non NULL | orphelins : 0 |
| FK-CommandeClient.idResponsableCommercial | CommandeClient.idResponsableCommercial -> ResponsableCommercial.utilisateurID | **PASS** | 18500 valeurs non NULL | orphelins : 0 |
| FK-LigneCommandeClient.idCommande | LigneCommandeClient.idCommande -> CommandeClient.idCommande | **PASS** | 55500 valeurs non NULL | orphelins : 0 |
| FK-LigneCommandeClient.idProduit | LigneCommandeClient.idProduit -> Produit.idProduit | **PASS** | 55500 valeurs non NULL | orphelins : 0 |
| FK-Stock.idProduit | Stock.idProduit -> Produit.idProduit | **PASS** | 2500 valeurs non NULL | orphelins : 0 |
| FK-Stock.idEntrepot | Stock.idEntrepot -> Entrepot.idEntrepot | **PASS** | 2500 valeurs non NULL | orphelins : 0 |
| FK-MouvementStock.idStock | MouvementStock.idStock -> Stock.idStock | **PASS** | 12000 valeurs non NULL | orphelins : 0 |
| FK-MouvementStock.idResponsableStocks | MouvementStock.idResponsableStocks -> ResponsableStocks.utilisateurID | **PASS** | 12000 valeurs non NULL | orphelins : 0 |
| FK-Expedition.idCommande | Expedition.idCommande -> CommandeClient.idCommande | **PASS** | 15000 valeurs non NULL | orphelins : 0 |
| FK-Expedition.idEntrepot | Expedition.idEntrepot -> Entrepot.idEntrepot | **PASS** | 15000 valeurs non NULL | orphelins : 0 |
| FK-Expedition.idResponsableLogistique | Expedition.idResponsableLogistique -> ResponsableLogistique.utilisateurID | **PASS** | 15000 valeurs non NULL | orphelins : 0 |
| FK-Livraison.idExpedition | Livraison.idExpedition -> Expedition.idExpedition | **PASS** | 15000 valeurs non NULL | orphelins : 0 |
| FK-Livraison.idVehicule | Livraison.idVehicule -> vehicule.idVehicule | **PASS** | 14259 valeurs non NULL | orphelins : 0 |
| FK-Livraison.idResponsableLogistique | Livraison.idResponsableLogistique -> ResponsableLogistique.utilisateurID | **PASS** | 13455 valeurs non NULL | orphelins : 0 |
| FK-evenementLivraison.idLivraison | evenementLivraison.idLivraison -> Livraison.idLivraison | **PASS** | 45000 valeurs non NULL | orphelins : 0 |
| FK-evenementLivraison.idResponsableLogistique | evenementLivraison.idResponsableLogistique -> ResponsableLogistique.utilisateurID | **PASS** | 45000 valeurs non NULL | orphelins : 0 |
| FK-Facture.idFournisseur | Facture.idFournisseur -> Fournisseur.idFournisseur | **PASS** | 800 valeurs non NULL | orphelins : 0 |
| FK-Facture.idClient | Facture.idClient -> client.idClient | **PASS** | 4200 valeurs non NULL | orphelins : 0 |
| FK-Facture.idCommande | Facture.idCommande -> CommandeClient.idCommande | **PASS** | 4200 valeurs non NULL | orphelins : 0 |
| FK-Facture.idCmdFournisseur | Facture.idCmdFournisseur -> commandeFournisseur.idCmdFournisseur | **PASS** | 800 valeurs non NULL | orphelins : 0 |
| FK-Facture.idResponsableFinancier | Facture.idResponsableFinancier -> ResponsableFinancier.utilisateurID | **PASS** | 5000 valeurs non NULL | orphelins : 0 |
| FK-PaiementSimule.idFacture | PaiementSimule.idFacture -> Facture.idFacture | **PASS** | 3 valeurs non NULL | orphelins : 0 |
| FK-PaiementSimule.idResponsableFinancier | PaiementSimule.idResponsableFinancier -> ResponsableFinancier.utilisateurID | **PASS** | 3 valeurs non NULL | orphelins : 0 |
| FK-PassageDocument.idDocumentPDF | PassageDocument.idDocumentPDF -> DocumentPDF.id | **PASS** | 0 valeurs non NULL | orphelins : 0 |
| FK-questionDocumentaire.utilisateurID | questionDocumentaire.utilisateurID -> Utilisateur.utilisateurID | **PASS** | 0 valeurs non NULL | orphelins : 0 |
| FK-reponseRAG.idQuestion | reponseRAG.idQuestion -> questionDocumentaire.idQuestion | **PASS** | 0 valeurs non NULL | orphelins : 0 |
| FK-Citation.idReponse | Citation.idReponse -> reponseRAG.idReponse | **PASS** | 0 valeurs non NULL | orphelins : 0 |
| FK-Citation.idPassage | Citation.idPassage -> PassageDocument.idPassage | **PASS** | 0 valeurs non NULL | orphelins : 0 |
| FK-Fournisseur.idResponsableAchats | Fournisseur.idResponsableAchats -> ResponsableAchats.utilisateurID | **PASS** | 50 valeurs non NULL | orphelins : 0 |
| FK-commandeFournisseur.idFournisseur | commandeFournisseur.idFournisseur -> Fournisseur.idFournisseur | **PASS** | 1500 valeurs non NULL | orphelins : 0 |
| FK-commandeFournisseur.idResponsableAchats | commandeFournisseur.idResponsableAchats -> ResponsableAchats.utilisateurID | **PASS** | 1500 valeurs non NULL | orphelins : 0 |
| FK-ligneCommandeFournisseur.idCmdFournisseur | ligneCommandeFournisseur.idCmdFournisseur -> commandeFournisseur.idCmdFournisseur | **PASS** | 4500 valeurs non NULL | orphelins : 0 |
| FK-ligneCommandeFournisseur.idProduit | ligneCommandeFournisseur.idProduit -> Produit.idProduit | **PASS** | 4500 valeurs non NULL | orphelins : 0 |

## 5. Nullabilité

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| NN-Role | Role : 3 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Utilisateur | Utilisateur : 11 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Administrateur | Administrateur : 1 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Directeur | Directeur : 1 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-ResponsableLogistique | ResponsableLogistique : 1 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-ResponsableFinancier | ResponsableFinancier : 1 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-ResponsableStocks | ResponsableStocks : 1 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-ResponsableAchats | ResponsableAchats : 1 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-ResponsableCommercial | ResponsableCommercial : 1 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-categorieProduit | categorieProduit : 2 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Produit | Produit : 9 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-client | client : 4 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-CommandeClient | CommandeClient : 6 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-LigneCommandeClient | LigneCommandeClient : 5 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Entrepot | Entrepot : 6 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Stock | Stock : 6 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-MouvementStock | MouvementStock : 6 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-vehicule | vehicule : 6 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Expedition | Expedition : 6 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Livraison | Livraison : 4 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-evenementLivraison | evenementLivraison : 5 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Facture | Facture : 4 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-PaiementSimule | PaiementSimule : 6 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-DocumentPDF | DocumentPDF : 6 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-PassageDocument | PassageDocument : 5 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-questionDocumentaire | questionDocumentaire : 4 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-reponseRAG | reponseRAG : 5 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Citation | Citation : 4 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-Fournisseur | Fournisseur : 5 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-commandeFournisseur | commandeFournisseur : 6 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |
| NN-ligneCommandeFournisseur | ligneCommandeFournisseur : 5 colonnes NOT NULL sans valeur manquante | **PASS** | conforme |

## 6. Unicité

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| UQ-01 | PaiementSimule.idResponsableFinancier respecte UNIQUE (1..1) | **PASS** | 3 paiements | 3 responsables distincts | doublons : 0 |

## 7. Chronologie

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| CHR-01 | Expedition.dateCreation >= CommandeClient.dateCommande | **PASS** | 0 violation(s) sur 15000 |
| CHR-02 | Livraison.datePrevue >= Expedition.dateCreation | **PASS** | 0 violation(s) sur 15000 |
| CHR-03 | Livraison.dateReelle >= Livraison.datePrevue | **PASS** | 0 violation(s) sur 13173 livraisons réelles |
| CHR-04 | evenementLivraison.date >= Expedition.dateCreation | **PASS** | 0 violation(s) sur 45000 |
| CHR-05 | Facture client.date >= CommandeClient.dateCommande | **PASS** | 0 violation(s) sur 4200 |
| CHR-06 | Facture fournisseur.date >= commandeFournisseur.dateCommande | **PASS** | 0 violation(s) sur 800 |
| CHR-07 | PaiementSimule.date >= Facture.date | **PASS** | 0 violation(s) sur 3 |
| CHR-08 | Aucune date postérieure à la date de référence | **PASS** | conforme |

## 8. Valeurs métier

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| POS-01 | Produit.prixUnitaire > 0 | **PASS** | 500 valeurs | minimum : 21.8400 | violations : 0 |
| POS-02 | Produit.poids > 0 | **PASS** | 500 valeurs | minimum : 0.3690 | violations : 0 |
| POS-03 | Produit.volume > 0 | **PASS** | 500 valeurs | minimum : 0.0022 | violations : 0 |
| POS-04 | LigneCommandeClient.quantite > 0 | **PASS** | 55500 valeurs | minimum : 1.0000 | violations : 0 |
| POS-05 | LigneCommandeClient.prixUnitaire > 0 | **PASS** | 55500 valeurs | minimum : 19.2800 | violations : 0 |
| POS-06 | ligneCommandeFournisseur.quantite > 0 | **PASS** | 4500 valeurs | minimum : 5.0000 | violations : 0 |
| POS-07 | ligneCommandeFournisseur.prixAchatUnitaire > 0 | **PASS** | 4500 valeurs | minimum : 12.5600 | violations : 0 |
| POS-08 | Stock.quantitePhysique >= 0 | **PASS** | 2500 valeurs | minimum : 0.9600 | violations : 0 |
| POS-09 | MouvementStock.quantite > 0 | **PASS** | 12000 valeurs | minimum : 1.0300 | violations : 0 |
| POS-10 | Facture.montant > 0 | **PASS** | 5000 valeurs | minimum : 2045.8900 | violations : 0 |
| POS-11 | PaiementSimule.montant > 0 | **PASS** | 3 valeurs | minimum : 277725.6500 | violations : 0 |
| POS-12 | vehicule.capacitePoids > 0 | **PASS** | 30 valeurs | minimum : 3500.0000 | violations : 0 |
| POS-13 | vehicule.capaciteVolume > 0 | **PASS** | 30 valeurs | minimum : 18.0000 | violations : 0 |
| POS-14 | vehicule.coutParKm > 0 | **PASS** | 30 valeurs | minimum : 5.0400 | violations : 0 |
| POS-15 | Entrepot.capacite > 0 | **PASS** | 5 valeurs | minimum : 19000.0000 | violations : 0 |

## 9. Cardinalités

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| CAR-01 | Héritage Utilisateur (1..1 par sous-classe, couverture complète) | **PASS** | Administrateur=1 | Directeur=2 | ResponsableLogistique=4 | ResponsableFinancier=3 | ResponsableStocks=5 | ResponsableAchats=4 | ResponsableCommercial=6 |
| CAR-02 | Role : 7 rôles distincts | **PASS** | 7 libellés distincts |
| CAR-03 | CommandeClient 1..1 — 1..* LigneCommandeClient (chaque commande >= 1 ligne) | **PASS** | 18500 commandes couvertes | min 3 | max 3 lignes |
| CAR-04 | commandeFournisseur 1..1 — 1..* ligneCommandeFournisseur | **PASS** | 1500 commandes couvertes | min 3 | max 3 lignes |
| CAR-05 | Expedition 1..1 — 1..* Livraison (une livraison par expédition) | **PASS** | 15000 expéditions couvertes | 15000 livraisons |
| CAR-06 | Livraison 1..1 — 0..* evenementLivraison (chaîne de statuts complète) | **PASS** | 15000 livraisons | min 3 | max 3 événements |
| CAR-07 | Facture rattachée à un seul émetteur (client XOR fournisseur) | **PASS** | client : 4200 | fournisseur : 800 | incohérentes : 0 |
| CAR-08 | Facture 1..1 — 0..* PaiementSimule (chaque paiement <= montant facturé) | **PASS** | 3 paiements contrôlés |
| CAR-09 | Produit 1..1 — 0..* Stock / Entrepot 1..1 — 0..* Stock (couple unique) | **PASS** | 2500 couples produit x entrepôt |
| CAR-10 | DocumentPDF en attente d'indexation (statutIndexation = EN_ATTENTE) | **PASS** | 40 documents | statut ['EN_ATTENTE'] |

## 10. Scénarios témoins

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| SC1-01 | 3 produits à stock résiduel 3-12 unités à Casablanca | **PASS** | ADL-PRD-0001=8 | ADL-PRD-0002=10 | ADL-PRD-0003=6 |
| SC1-02 | Références ADL-PRD-0001 à 0003 présentes et actives | **PASS** | ADL-PRD-0001, ADL-PRD-0002, ADL-PRD-0003 |
| SC1-03 | 60 commandes d'afflux sur 7 jours contenant les 3 références | **PASS** | 60 commandes | 180 lignes | 2649 unités | plus ancienne : 2026-12-04 |
| SC2-01 | 20 premières commandes au statut VALIDEE livrées à Casablanca | **PASS** | 20 commandes | statut et ville conformes |
| SC2-02 | Charges pondérales et volumiques compatibles avec la flotte mobilisée | **PASS** | 10281 kg / 30000 kg de capacité | 3 véhicules |
| SC3-01 | 10 factures fournisseurs échues à J+3 et non réglées | **PASS** | total 2 104 542.05 MAD |
| SC3-02 | 15 grosses factures clients encaissables à J+40 | **PASS** | total 6 111 097.71 MAD |
| SC3-03 | Décalage temporel sorties J+3 / encaissements J+40 documenté | **PASS** | besoin immédiat 2 104 542 MAD vs rentrées J+40 6 111 098 MAD |
| SC4-01 | 40 PDF multi-sections valides dans output/pdfs | **PASS** | 40 PDF valides | 2 page(s) | taille moyenne 5 Ko |
| SC4-02 | DocumentPDF alignés sur les fichiers et en statut EN_ATTENTE | **PASS** | 40 lignes | 35 titres distincts |
| SC4-03 | Répartition 4 x 10 types documentaires | **PASS** | bon_livraison=10, contrat_affacturage=10, contrat_fournisseur=10, procedure_entrepot=10 |

## 11. Conformité des données

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| FIC-01 | E-mails 100 % fictifs sur le domaine réservé .example (atlas-logistics.example) | **PASS** | 25 comptes |
| FIC-02 | CIN au format synthétique (2 lettres + 6 chiffres) | **PASS** | aucune CIN réelle reprise |
| FIC-03 | Immatriculations générées (5 chiffres-lettre-chiffre) | **PASS** | 30 véhicules |
| FIC-04 | Aucune coordonnée bancaire (IBAN / RIB) dans le jeu de données | **PASS** | 0 occurrence(s) détectée(s) |
| FIC-05 | Mots de passe stockés sous forme de hachage synthétique | **PASS** | aucun mot de passe en clair |

## 12. Tables vides

| ID | Contrôle | Résultat | Détail |
|---|---|---|---|
| VID-PassageDocument | PassageDocument vide (traitement SSAI-55 ultérieur) | **PASS** | 0 ligne(s) |
| VID-questionDocumentaire | questionDocumentaire vide (traitement SSAI-55 ultérieur) | **PASS** | 0 ligne(s) |
| VID-reponseRAG | reponseRAG vide (traitement SSAI-55 ultérieur) | **PASS** | 0 ligne(s) |
| VID-Citation | Citation vide (traitement SSAI-55 ultérieur) | **PASS** | 0 ligne(s) |

## Anomalies

Aucune anomalie détectée. Tous les contrôles sont au statut PASS.

## Conclusion

Le jeu de données **Atlas Distribution Logistics** contient **176 200 lignes** réparties sur 31 tables, 40 documents PDF et un script `seed.sql` complet.
Le taux de conformité s'établit à **100.00 %** (196/196 contrôles) : **100% PASS**.

_Rapport généré par `src/validate_dataset.py` — graine 42, date de référence 2026-12-10._
