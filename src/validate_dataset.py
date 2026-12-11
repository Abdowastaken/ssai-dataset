#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate_dataset.py — SmartSupply AI / Sprint 1 · G5
===================================================

Contrôle automatique du jeu de données produit par `generate_dataset.py` :

* présence des 31 tables, des 40 PDF et du script SQL ;
* volumes générés vs cibles §10 du config.json ;
* unicité et non-nullité des clés primaires ;
* intégrité référentielle (0 FK orpheline) ;
* respect des règles de nullabilité du dictionnaire de données ;
* contrainte UNIQUE `PaiementSimule.idResponsableFinancier` ;
* chronologie des dates (expédition >= commande, livraison >= expédition...) ;
* positivité des quantités et montants ;
* cardinalités UML (1..*, 0..*, 1..1) et héritage des rôles ;
* scénarios témoins 1 à 4 ;
* absence de données personnelles ou bancaires réelles.

Le rapport Markdown est écrit dans `docs/rapport_controle.md`.
Code retour : 0 si 100 % PASS, 1 sinon.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
CSV_DIR = ROOT / CFG["paths"]["csv"]
SQL_FILE = ROOT / CFG["paths"]["sql"] / "seed.sql"
PDF_DIR = ROOT / CFG["paths"]["pdfs"]
DOCS = ROOT / CFG["paths"]["docs"]
WITNESS = DOCS / "witness_scenarios.json"
REPORT = DOCS / "rapport_controle.md"

REF = pd.Timestamp(CFG["reference_date"])
V = CFG["volumes"]
SPLITS = CFG["splits"]["Facture"]

RESULTS: list[dict] = []
_CACHE: dict[str, pd.DataFrame] = {}


# ---------------------------------------------------------------------------
# Lecture du DDL et des CSV
# ---------------------------------------------------------------------------
def parse_schema():
    """Extrait tables, colonnes (PK / NN / UNIQUE) et FK depuis seed.sql."""
    text = SQL_FILE.read_text(encoding="utf-8")
    tables: dict[str, list[dict]] = {}
    for m in re.finditer(r"CREATE TABLE (\w+) \((.*?)\n\);", text, re.S):
        name, body = m.group(1), m.group(2)
        cols = []
        for raw in body.splitlines():
            line = raw.strip().rstrip(",")
            if not line:
                continue
            cm = re.match(r"^(\w+)\s+([A-Za-z]+(?:\(\d+(?:,\d+)?\))?)\s*(.*)$", line)
            if not cm:
                continue
            rest = cm.group(3).upper()
            cols.append({
                "name": cm.group(1),
                "type": cm.group(2),
                "nullable": "NOT NULL" not in rest,
                "pk": "PRIMARY KEY" in rest,
                "unique": "UNIQUE" in rest,
            })
        tables[name] = cols

    fks = []
    for m in re.finditer(
            r"ALTER TABLE (\w+) ADD CONSTRAINT \w+ FOREIGN KEY \((\w+)\) "
            r"REFERENCES (\w+)\((\w+)\);", text):
        fks.append({"table": m.group(1), "col": m.group(2),
                    "parent": m.group(3), "pcol": m.group(4)})
    return tables, fks


def load(table: str) -> pd.DataFrame:
    if table not in _CACHE:
        path = CSV_DIR / f"{table}.csv"
        if not path.exists():
            raise FileNotFoundError(f"CSV manquant : {path}")
        _CACHE[table] = pd.read_csv(path, dtype=str, keep_default_na=False,
                                    encoding="utf-8")
    return _CACHE[table]


def values(table: str, col: str) -> pd.Series:
    return load(table)[col]


def non_empty(series: pd.Series) -> pd.Series:
    return series[series.astype(str).str.len() > 0]


def to_dt(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series.replace("", None), errors="coerce")


def to_num(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series.replace("", None), errors="coerce")


def add(section: str, cid: str, label: str, ok: bool, detail: str = ""):
    RESULTS.append({"section": section, "id": cid, "label": label,
                    "ok": bool(ok), "detail": detail})


def pct(ok: bool) -> str:
    return "PASS" if ok else "FAIL"


# ---------------------------------------------------------------------------
# Contrôles
# ---------------------------------------------------------------------------
def check_artifacts():
    csvs = list(CSV_DIR.glob("*.csv"))
    pdfs = list(PDF_DIR.glob("*.pdf"))
    add("Artefacts", "ART-01", "31 fichiers CSV présents",
        len(csvs) == 31, f"{len(csvs)} fichiers dans output/csv")
    add("Artefacts", "ART-02", "Script SQL seed.sql généré",
        SQL_FILE.exists() and SQL_FILE.stat().st_size > 1000,
        f"{SQL_FILE.stat().st_size / 1e6:.1f} Mo" if SQL_FILE.exists() else "absent")
    add("Artefacts", "ART-03", "40 fichiers PDF présents",
        len(pdfs) == V["DocumentPDF"],
        f"{len(pdfs)} PDF dans output/pdfs")
    add("Artefacts", "ART-04", "Fichier de témoins JSON présent",
        WITNESS.exists(), WITNESS.relative_to(ROOT).as_posix())


def check_volumes():
    for table, target in V.items():
        n = len(load(table))
        add("Volumes §10", f"VOL-{table}", f"{table} : {target} lignes attendues",
            n == target, f"généré : {n} | écart : {n - target:+d}")
    fc = len(non_empty(values("Facture", "idClient")))
    ff = len(non_empty(values("Facture", "idFournisseur")))
    add("Volumes §10", "VOL-Facture.client",
        f"Facture client : {SPLITS['client']} attendues",
        fc == SPLITS["client"], f"généré : {fc} | écart : {fc - SPLITS['client']:+d}")
    add("Volumes §10", "VOL-Facture.fournisseur",
        f"Facture fournisseur : {SPLITS['fournisseur']} attendues",
        ff == SPLITS["fournisseur"], f"généré : {ff} | écart : {ff - SPLITS['fournisseur']:+d}")


def check_primary_keys(schema):
    for table, cols in schema.items():
        pk = next((c["name"] for c in cols if c["pk"]), None)
        if pk is None:
            add("Clés primaires", f"PK-{table}", f"{table} : clé primaire déclarée",
                False, "aucune PK dans le DDL")
            continue
        s = values(table, pk)
        nulls = int((s.astype(str).str.len() == 0).sum())
        dups = int(s.duplicated().sum())
        add("Clés primaires", f"PK-{table}",
            f"{table}.{pk} unique et non NULL",
            nulls == 0 and dups == 0,
            f"{len(s)} valeurs | doublons : {dups} | NULL : {nulls}")


def check_foreign_keys(fks):
    for fk in fks:
        child = load(fk["table"])
        parent = set(values(fk["parent"], fk["pcol"]).astype(str))
        vals = non_empty(child[fk["col"]]).astype(str)
        orphelins = int((~vals.isin(parent)).sum())
        add("Intégrité référentielle", f"FK-{fk['table']}.{fk['col']}",
            f"{fk['table']}.{fk['col']} -> {fk['parent']}.{fk['pcol']}",
            orphelins == 0,
            f"{len(vals)} valeurs non NULL | orphelins : {orphelins}")


def check_nullability(schema):
    for table, cols in schema.items():
        problems = []
        nn = 0
        for c in cols:
            if c["nullable"]:
                continue
            nn += 1
            n = int((load(table)[c["name"]].astype(str).str.len() == 0).sum())
            if n:
                problems.append(f"{c['name']}={n}")
        add("Nullabilité", f"NN-{table}",
            f"{table} : {nn} colonnes NOT NULL sans valeur manquante",
            not problems, "conforme" if not problems else ", ".join(problems))


def check_unique():
    s = values("PaiementSimule", "idResponsableFinancier")
    dups = int(s.duplicated().sum())
    add("Unicité", "UQ-01",
        "PaiementSimule.idResponsableFinancier respecte UNIQUE (1..1)",
        dups == 0,
        f"{len(s)} paiements | {s.nunique()} responsables distincts | doublons : {dups}")


def check_chronology():
    cc = load("CommandeClient")[["idCommande", "dateCommande"]]
    exp = load("Expedition")
    j = exp.merge(cc, on="idCommande", how="left")
    add("Chronologie", "CHR-01",
        "Expedition.dateCreation >= CommandeClient.dateCommande",
        int((to_dt(j.dateCreation) < to_dt(j.dateCommande)).sum()) == 0,
        f"{(to_dt(j.dateCreation) < to_dt(j.dateCommande)).sum()} violation(s) sur {len(j)}")

    lv = load("Livraison").merge(
        exp[["idExpedition", "dateCreation"]], on="idExpedition", how="left")
    bad = int((to_dt(lv.datePrevue) < to_dt(lv.dateCreation)).sum())
    add("Chronologie", "CHR-02",
        "Livraison.datePrevue >= Expedition.dateCreation", bad == 0,
        f"{bad} violation(s) sur {len(lv)}")

    reel = lv[lv.dateReelle.astype(str).str.len() > 0]
    bad = int((to_dt(reel.dateReelle) < to_dt(reel.datePrevue)).sum())
    add("Chronologie", "CHR-03",
        "Livraison.dateReelle >= Livraison.datePrevue", bad == 0,
        f"{bad} violation(s) sur {len(reel)} livraisons réelles")

    ev = load("evenementLivraison").merge(
        lv[["idLivraison", "dateCreation"]], on="idLivraison", how="left")
    bad = int((to_dt(ev.date) < to_dt(ev.dateCreation)).sum())
    add("Chronologie", "CHR-04",
        "evenementLivraison.date >= Expedition.dateCreation", bad == 0,
        f"{bad} violation(s) sur {len(ev)}")

    fc = load("Facture")
    cli = fc[fc.idClient.astype(str).str.len() > 0].merge(
        cc, left_on="idCommande", right_on="idCommande", how="left")
    bad = int((to_dt(cli.date) < to_dt(cli.dateCommande)).sum())
    add("Chronologie", "CHR-05",
        "Facture client.date >= CommandeClient.dateCommande", bad == 0,
        f"{bad} violation(s) sur {len(cli)}")

    cf = load("commandeFournisseur")[["idCmdFournisseur", "dateCommande"]]
    frn = fc[fc.idFournisseur.astype(str).str.len() > 0].merge(
        cf, left_on="idCmdFournisseur", right_on="idCmdFournisseur", how="left")
    bad = int((to_dt(frn.date) < to_dt(frn.dateCommande)).sum())
    add("Chronologie", "CHR-06",
        "Facture fournisseur.date >= commandeFournisseur.dateCommande", bad == 0,
        f"{bad} violation(s) sur {len(frn)}")

    pay = load("PaiementSimule").merge(
        fc[["idFacture", "date"]].rename(columns={"date": "dateFacture"}),
        on="idFacture", how="left")
    bad = int((to_dt(pay.date) < to_dt(pay.dateFacture)).sum())
    add("Chronologie", "CHR-07",
        "PaiementSimule.date >= Facture.date", bad == 0,
        f"{bad} violation(s) sur {len(pay)}")

    future = []
    for table, col in [("CommandeClient", "dateCommande"),
                       ("commandeFournisseur", "dateCommande"),
                       ("Expedition", "dateCreation"),
                       ("Livraison", "datePrevue"),
                       ("Livraison", "dateReelle"),
                       ("evenementLivraison", "date"),
                       ("MouvementStock", "dateMouvement"),
                       ("DocumentPDF", "dateAjout"),
                       ("Facture", "date")]:
        d = to_dt(values(table, col)).max()
        if pd.notna(d) and d > REF + pd.Timedelta(days=1):
            future.append(f"{table}.{col}={d.date()}")
    add("Chronologie", "CHR-08",
        "Aucune date postérieure à la date de référence", not future,
        "conforme" if not future else ", ".join(future))


def check_positivity():
    checks = [
        ("Produit", "prixUnitaire", ">", 0),
        ("Produit", "poids", ">", 0),
        ("Produit", "volume", ">", 0),
        ("LigneCommandeClient", "quantite", ">", 0),
        ("LigneCommandeClient", "prixUnitaire", ">", 0),
        ("ligneCommandeFournisseur", "quantite", ">", 0),
        ("ligneCommandeFournisseur", "prixAchatUnitaire", ">", 0),
        ("Stock", "quantitePhysique", ">=", 0),
        ("MouvementStock", "quantite", ">", 0),
        ("Facture", "montant", ">", 0),
        ("PaiementSimule", "montant", ">", 0),
        ("vehicule", "capacitePoids", ">", 0),
        ("vehicule", "capaciteVolume", ">", 0),
        ("vehicule", "coutParKm", ">", 0),
        ("Entrepot", "capacite", ">", 0),
    ]
    for i, (table, col, op, bound) in enumerate(checks, 1):
        s = to_num(values(table, col))
        bad = int((s < bound).sum()) if op == ">=" else int((s <= bound).sum())
        add("Valeurs métier", f"POS-{i:02d}",
            f"{table}.{col} {op} {bound}", bad == 0,
            f"{len(s)} valeurs | minimum : {s.min():.4f} | violations : {bad}")


def check_cardinality():
    users = load("Utilisateur")
    ok = True
    details = []
    for r in CFG["roles"]:
        sub = r["NomRole"].replace(" ", "")
        ids = set(load(sub).utilisateurID.astype(str))
        attendu = set(users.loc[users.id_role == str(r["id_role"]), "utilisateurID"].astype(str))
        ok &= ids == attendu
        details.append(f"{sub}={len(ids)}")
    add("Cardinalités", "CAR-01",
        "Héritage Utilisateur (1..1 par sous-classe, couverture complète)",
        ok and len(set().union(*[set(load(r["NomRole"].replace(" ", "")).utilisateurID)
                                 for r in CFG["roles"]])) == len(users),
        " | ".join(details))

    add("Cardinalités", "CAR-02", "Role : 7 rôles distincts",
        len(load("Role")) == 7 and load("Role").NomRole.nunique() == 7,
        f"{load('Role').NomRole.nunique()} libellés distincts")

    lignes = load("LigneCommandeClient")
    par_cmd = lignes.groupby("idCommande").size()
    add("Cardinalités", "CAR-03",
        "CommandeClient 1..1 — 1..* LigneCommandeClient (chaque commande >= 1 ligne)",
        len(par_cmd) == V["CommandeClient"] and par_cmd.min() >= 1,
        f"{len(par_cmd)} commandes couvertes | min {par_cmd.min()} | max {par_cmd.max()} lignes")

    lf = load("ligneCommandeFournisseur")
    par_cf = lf.groupby("idCmdFournisseur").size()
    add("Cardinalités", "CAR-04",
        "commandeFournisseur 1..1 — 1..* ligneCommandeFournisseur",
        len(par_cf) == V["commandeFournisseur"] and par_cf.min() >= 1,
        f"{len(par_cf)} commandes couvertes | min {par_cf.min()} | max {par_cf.max()} lignes")

    liv = load("Livraison")
    add("Cardinalités", "CAR-05",
        "Expedition 1..1 — 1..* Livraison (une livraison par expédition)",
        liv.idExpedition.nunique() == V["Expedition"] and len(liv) == V["Expedition"],
        f"{liv.idExpedition.nunique()} expéditions couvertes | {len(liv)} livraisons")

    ev = load("evenementLivraison").groupby("idLivraison").size()
    add("Cardinalités", "CAR-06",
        "Livraison 1..1 — 0..* evenementLivraison (chaîne de statuts complète)",
        len(ev) == V["Livraison"] and ev.min() == 3,
        f"{len(ev)} livraisons | min {ev.min()} | max {ev.max()} événements")

    fc = load("Facture")
    cli = fc.idClient.astype(str).str.len() > 0
    frn = fc.idFournisseur.astype(str).str.len() > 0
    coherent = ((cli & ~frn & (fc.idCommande.astype(str).str.len() > 0)
                 & (fc.idCmdFournisseur.astype(str).str.len() == 0))
                | (~cli & frn & (fc.idCmdFournisseur.astype(str).str.len() > 0)
                   & (fc.idCommande.astype(str).str.len() == 0)))
    add("Cardinalités", "CAR-07",
        "Facture rattachée à un seul émetteur (client XOR fournisseur)",
        bool((cli ^ frn).all()) and bool(coherent.all()),
        f"client : {int(cli.sum())} | fournisseur : {int(frn.sum())} | incohérentes : {int((~coherent).sum())}")

    pay = load("PaiementSimule").merge(
        fc[["idFacture", "montant"]].rename(columns={"montant": "montantFacture"}),
        on="idFacture", how="left")
    ok_pay = bool((to_num(pay.montant) <= to_num(pay.montantFacture)).all())
    add("Cardinalités", "CAR-08",
        "Facture 1..1 — 0..* PaiementSimule (chaque paiement <= montant facturé)",
        ok_pay, f"{len(pay)} paiements contrôlés")

    stock = load("Stock")
    paires = stock.groupby(["idProduit", "idEntrepot"]).size()
    add("Cardinalités", "CAR-09",
        "Produit 1..1 — 0..* Stock / Entrepot 1..1 — 0..* Stock (couple unique)",
        len(paires) == V["Stock"] and paires.max() == 1 and
        stock.idProduit.nunique() == V["Produit"] and
        stock.idEntrepot.nunique() == V["Entrepot"],
        f"{len(paires)} couples produit x entrepôt")

    doc = load("DocumentPDF")
    add("Cardinalités", "CAR-10",
        "DocumentPDF en attente d'indexation (statutIndexation = EN_ATTENTE)",
        bool((doc.statutIndexation == CFG["scenario_4_rag"]["statutIndexation"]).all())
        and bool((doc.dateIndexation.astype(str).str.len() == 0).all()),
        f"{len(doc)} documents | statut {doc.statutIndexation.unique().tolist()}")


# ---------------------------------------------------------------------------
# Scénarios témoins, conformité des données, tables vides
# ---------------------------------------------------------------------------
def check_scenarios(w: dict):
    sc1, sc2, sc3, sc4 = (CFG["scenario_1_stockout"], CFG["scenario_2_vrp"],
                          CFG["scenario_3_cashflow"], CFG["scenario_4_rag"])

    # --- Scénario 1 -----------------------------------------------------
    s1 = w["scenario_1_rupture_stock"]
    stock = load("Stock").set_index("idStock")
    ok_stock, det = True, []
    for p in s1["produits"]:
        q = float(stock.loc[p["idStock"], "quantitePhysique"])
        ok_stock &= sc1["stock_min"] <= q <= sc1["stock_max"]
        det.append(f"{p['reference']}={q:g}")
    add("Scénarios témoins", "SC1-01",
        "3 produits à stock résiduel 3-12 unités à Casablanca", ok_stock,
        " | ".join(det))

    refs = set(load("Produit").reference)
    add("Scénarios témoins", "SC1-02",
        "Références ADL-PRD-0001 à 0003 présentes et actives",
        set(sc1["produits_references"]).issubset(refs)
        and bool(load("Produit").set_index("reference")
                 .loc[sc1["produits_references"], "actif"].eq("True").all()),
        ", ".join(sc1["produits_references"]))

    surge = s1["afflux"]["commandeIds"]
    cc = load("CommandeClient").set_index("idCommande")
    lignes = load("LigneCommandeClient")
    sub = lignes[lignes.idCommande.isin(surge)]
    ids_prod = {p["idProduit"] for p in s1["produits"]}
    recentes = to_dt(cc.loc[surge, "dateCommande"])
    add("Scénarios témoins", "SC1-03",
        "60 commandes d'afflux sur 7 jours contenant les 3 références",
        len(surge) == sc1["commandes_afflux"]
        and bool((cc.loc[surge, "statut"] == "VALIDEE").all())
        and bool((recentes >= REF - pd.Timedelta(days=sc1["fenetre_jours"])).all())
        and ids_prod.issubset(set(sub.idProduit)),
        f"{len(surge)} commandes | {len(sub)} lignes | "
        f"{int(to_num(sub.quantite).sum())} unités | "
        f"plus ancienne : {recentes.min().date()}")

    # --- Scénario 2 -----------------------------------------------------
    s2 = w["scenario_2_tournee_vrp"]
    ids2 = [c["idCommande"] for c in s2["commandes"]]
    ok_statut = bool((cc.loc[ids2, "statut"] == sc2["statut"]).all())
    ok_ville = bool(cc.loc[ids2, "adresseLivraison"].str.contains(sc2["ville"]).all())
    add("Scénarios témoins", "SC2-01",
        f"20 premières commandes au statut {sc2['statut']} livrées à {sc2['ville']}",
        len(ids2) == sc2["nb_commandes"] and ok_statut and ok_ville,
        f"{len(ids2)} commandes | statut et ville conformes")

    produit = load("Produit").set_index("idProduit")
    poids = to_num(produit.poids)
    lignes2 = lignes[lignes.idCommande.isin(ids2)].copy()
    lignes2["poids"] = to_num(lignes2.quantite) * lignes2.idProduit.map(poids)
    charges = lignes2.groupby("idCommande").poids.sum()
    ok_flotte = True
    for v in s2["flotte"]:
        ok_flotte &= v["poidsCharge"] <= v["capacitePoids"] + 1e-6
        ok_flotte &= v["volumeCharge"] <= v["capaciteVolume"] + 1e-6
    assignees = [i for v in s2["flotte"] for i in v["commandeIds"]]
    add("Scénarios témoins", "SC2-02",
        "Charges pondérales et volumiques compatibles avec la flotte mobilisée",
        ok_flotte and sorted(assignees) == sorted(ids2)
        and charges.sum() <= s2["totaux"]["capacitePoidsKg"] + 1e-6,
        f"{charges.sum():.0f} kg / {s2['totaux']['capacitePoidsKg']:.0f} kg de capacité "
        f"| {len(s2['flotte'])} véhicules")

    # --- Scénario 3 -----------------------------------------------------
    s3 = w["scenario_3_tension_tresorerie"]
    fc = load("Facture").set_index("idFacture")
    payes = set(load("PaiementSimule").idFacture)
    ok_frn, ok_cli = True, True
    for f in s3["facturesFournisseur"]:
        echeance = pd.Timestamp(fc.loc[f["idFacture"], "date"]) + pd.Timedelta(
            days=sc3["delai_paiement_fournisseur_jours"])
        ok_frn &= (echeance.normalize() == REF.normalize()
                   + pd.Timedelta(days=sc3["echeance_fournisseur_jours"]))
        ok_frn &= f["idFacture"] not in payes
    for f in s3["facturesClient"]:
        echeance = pd.Timestamp(fc.loc[f["idFacture"], "date"]) + pd.Timedelta(
            days=sc3["delai_paiement_client_jours"])
        ok_cli &= (echeance.normalize() == REF.normalize()
                   + pd.Timedelta(days=sc3["echeance_client_jours"]))
    add("Scénarios témoins", "SC3-01",
        "10 factures fournisseurs échues à J+3 et non réglées",
        len(s3["facturesFournisseur"]) == sc3["factures_fournisseur"] and ok_frn,
        f"total {s3['synthese']['sortiesJ3']:,.2f} MAD".replace(",", " "))
    add("Scénarios témoins", "SC3-02",
        "15 grosses factures clients encaissables à J+40",
        len(s3["facturesClient"]) == sc3["factures_client"] and ok_cli,
        f"total {s3['synthese']['encaissementsJ40']:,.2f} MAD".replace(",", " "))
    add("Scénarios témoins", "SC3-03",
        "Décalage temporel sorties J+3 / encaissements J+40 documenté",
        s3["synthese"]["sortiesJ3"] > 0 and s3["synthese"]["encaissementsJ40"] > 0,
        f"besoin immédiat {s3['synthese']['sortiesJ3']:,.0f} MAD vs "
        f"rentrées J+40 {s3['synthese']['encaissementsJ40']:,.0f} MAD".replace(",", " "))

    # --- Scénario 4 -----------------------------------------------------
    docs = w["scenario_4_corpus_rag"]["documents"]
    fichiers = PDF_DIR.glob("*.pdf")
    ok_pdf, tailles, pages = True, [], []
    for d in docs:
        p = ROOT / d["emplacement"]
        if not p.exists() or p.stat().st_size < 2_000:
            ok_pdf = False
            continue
        raw = p.read_bytes()
        nb = len(re.findall(rb"/Type\s*/Page[^s]", raw))
        ok_pdf &= raw[:5] == b"%PDF-" and nb >= 2
        tailles.append(p.stat().st_size)
        pages.append(nb)
    doc = load("DocumentPDF")
    pages_txt = (f"{min(pages)} page(s)" if pages and min(pages) == max(pages)
                 else f"{min(pages) if pages else 0}-{max(pages) if pages else 0} pages")
    add("Scénarios témoins", "SC4-01",
        "40 PDF multi-sections valides dans output/pdfs",
        ok_pdf and len(list(fichiers)) == sc4["nb_pdf"] and len(docs) == sc4["nb_pdf"],
        f"{len(tailles)} PDF valides | {pages_txt} | "
        f"taille moyenne {np.mean(tailles) / 1024 if tailles else 0:.0f} Ko")
    add("Scénarios témoins", "SC4-02",
        "DocumentPDF alignés sur les fichiers et en statut EN_ATTENTE",
        set(doc.emplacement) == {d["emplacement"] for d in docs}
        and bool((doc.statutIndexation == sc4["statutIndexation"]).all()),
        f"{len(doc)} lignes | {doc.titre.nunique()} titres distincts")
    types = pd.Series([d["type"] for d in docs]).value_counts().to_dict()
    add("Scénarios témoins", "SC4-03",
        "Répartition 4 x 10 types documentaires",
        all(types.get(t, 0) == 10 for t in sc4["types"]),
        ", ".join(f"{k}={v}" for k, v in sorted(types.items())))


def check_fictional():
    users = load("Utilisateur")
    domain = CFG["company"]["domaine_email"]
    ok_mail = bool(users.email.str.endswith("@" + domain).all())
    add("Conformité des données", "FIC-01",
        f"E-mails 100 % fictifs sur le domaine réservé .example ({domain})",
        ok_mail, f"{len(users)} comptes")

    cin_ok = bool(users.CIN.str.fullmatch(r"[A-Z]{2}\d{6}").all())
    add("Conformité des données", "FIC-02",
        "CIN au format synthétique (2 lettres + 6 chiffres)",
        cin_ok, "aucune CIN réelle reprise")

    veh = load("vehicule")
    add("Conformité des données", "FIC-03",
        "Immatriculations générées (5 chiffres-lettre-chiffre)",
        bool(veh.immatriculation.str.fullmatch(r"\d{5}-[A-Z]-\d").all()),
        f"{len(veh)} véhicules")

    iban = re.compile(r"\b[A-Z]{2}\d{2}[A-Z0-9]{11,30}\b")
    rib = re.compile(r"\b\d{20,24}\b")
    suspect = 0
    for table in ["Utilisateur", "client", "Fournisseur"]:
        df = load(table)
        for col in df.columns:
            if df[col].dtype == object or str(df[col].dtype).startswith("str"):
                vals = df[col].astype(str)
                suspect += int(vals.str.contains(iban, regex=True).sum())
                suspect += int(vals.str.contains(rib, regex=True).sum())
    add("Conformité des données", "FIC-04",
        "Aucune coordonnée bancaire (IBAN / RIB) dans le jeu de données",
        suspect == 0, f"{suspect} occurrence(s) détectée(s)")

    add("Conformité des données", "FIC-05",
        "Mots de passe stockés sous forme de hachage synthétique",
        bool(users.motDePasse.str.startswith("$2b$12$").all()),
        "aucun mot de passe en clair")


def check_empty_tables():
    for table in ["PassageDocument", "questionDocumentaire", "reponseRAG", "Citation"]:
        n = len(load(table))
        add("Tables vides", f"VID-{table}",
            f"{table} vide (traitement SSAI-55 ultérieur)", n == 0,
            f"{n} ligne(s)")


# ---------------------------------------------------------------------------
# Rapport Markdown
# ---------------------------------------------------------------------------
SECTION_ORDER = ["Artefacts", "Clés primaires",
                 "Intégrité référentielle", "Nullabilité", "Unicité",
                 "Chronologie", "Valeurs métier", "Cardinalités",
                 "Scénarios témoins", "Conformité des données", "Tables vides"]


def write_report():
    total = len(RESULTS)
    passed = sum(r["ok"] for r in RESULTS)
    rate = 100.0 * passed / total if total else 0.0
    verdict = "100% PASS" if passed == total else "ÉCHEC"
    anomalies = [r for r in RESULTS if not r["ok"]]

    L = []
    L.append("# Rapport de contrôle qualité — Jeu de données synthétique SmartSupply AI")
    L.append("")
    L.append("| | |")
    L.append("|---|---|")
    L.append(f"| **Entreprise** | {CFG['company']['nom']} ({CFG['company']['pays']}) |")
    L.append(f"| **Livrable** | {CFG['project']} — {CFG['deliverable']} |")
    L.append(f"| **Graine (seed)** | {CFG['seed']} |")
    L.append(f"| **Date de référence** | {CFG['reference_date']} |")
    L.append(f"| **Sources** | `SmartSupply_AI_Dictionnaire_de_donnees_1.pdf`, "
             f"`Diagramme_de_classe_smartSupply_AI.drawio` |")
    L.append(f"| **Contrôles exécutés** | {total} |")
    L.append(f"| **Contrôles réussis** | {passed} |")
    L.append(f"| **Taux de conformité** | {rate:.2f} % |")
    L.append(f"| **Verdict** | **{verdict}** |")
    L.append("")
    if not anomalies:
        L.append(f"> **100% PASS** — aucun écart détecté sur les {total} contrôles. "
                 "Le jeu de données est reproductible et conforme au dictionnaire de données.")
    else:
        L.append(f"> **{len(anomalies)} anomalie(s)** détectée(s) — voir la section "
                 "« Anomalies » en fin de rapport.")
    L.append("")

    L.append("## 1. Volumes générés vs cibles §10")
    L.append("")
    L.append("| Table | Cible §10 | Généré | Écart | Résultat |")
    L.append("|---|---:|---:|---:|---|")
    for r in RESULTS:
        if r["section"] != "Volumes §10":
            continue
        m = re.match(r"généré : (\d+) \| écart : ([+-]?\d+)", r["detail"])
        gen, ecart = (m.group(1), m.group(2)) if m else ("-", "-")
        cible = int(re.findall(r"(\d+) ", r["label"])[0]) if re.findall(r"(\d+) ", r["label"]) else "-"
        L.append(f"| `{r['id'].replace('VOL-', '')}` | {cible} | {gen} | {ecart} | {pct(r['ok'])} |")
    total_rows = sum(len(load(t)) for t in V)
    L.append(f"| **TOTAL** | | **{total_rows:,}** | | |".replace(",", " "))
    L.append("")

    for i, section in enumerate(SECTION_ORDER, start=2):
        rows = [r for r in RESULTS if r["section"] == section]
        if not rows:
            continue
        L.append(f"## {i}. {section}")
        L.append("")
        L.append("| ID | Contrôle | Résultat | Détail |")
        L.append("|---|---|---|---|")
        for r in rows:
            L.append(f"| {r['id']} | {r['label']} | **{pct(r['ok'])}** | {r['detail']} |")
        L.append("")

    L.append("## Anomalies")
    L.append("")
    if anomalies:
        for r in anomalies:
            L.append(f"- **{r['id']}** — {r['label']} : {r['detail']}")
    else:
        L.append("Aucune anomalie détectée. Tous les contrôles sont au statut PASS.")
    L.append("")
    L.append("## Conclusion")
    L.append("")
    rows_txt = f"{total_rows:,}".replace(",", " ")
    L.append(f"Le jeu de données **{CFG['company']['nom']}** contient **{rows_txt} lignes** "
             f"réparties sur 31 tables, 40 documents PDF et un script `seed.sql` complet.")
    L.append(f"Le taux de conformité s'établit à **{rate:.2f} %** "
             f"({passed}/{total} contrôles) : **{verdict}**.")
    L.append("")
    L.append(f"_Rapport généré par `src/validate_dataset.py` — graine {CFG['seed']}, "
             f"date de référence {CFG['reference_date']}._")

    REPORT.write_text("\n".join(L) + "\n", encoding="utf-8")
    return total, passed, rate, verdict


# ---------------------------------------------------------------------------
# Programme principal
# ---------------------------------------------------------------------------
def main() -> int:
    print("=" * 78)
    print("Validation du jeu de données — Atlas Distribution Logistics")
    print("=" * 78)

    schema, fks = parse_schema()
    check_artifacts()
    check_volumes()
    check_primary_keys(schema)
    check_foreign_keys(fks)
    check_nullability(schema)
    check_unique()
    check_chronology()
    check_positivity()
    check_cardinality()

    if WITNESS.exists():
        w = json.loads(WITNESS.read_text(encoding="utf-8"))
        try:
            check_scenarios(w)
        except Exception as exc:  # noqa: BLE001 — un scénario cassé ne doit pas
            add("Scénarios témoins", "SC-ERR", "Contrôle des scénarios témoins",
                False, f"erreur : {exc}")
    else:
        add("Scénarios témoins", "SC-ERR", "Fichier de témoins disponible",
            False, "docs/witness_scenarios.json absent")

    check_fictional()
    check_empty_tables()

    total, passed, rate, verdict = write_report()

    for r in RESULTS:
        if not r["ok"]:
            print(f"  FAIL  {r['id']:<18} {r['label']} — {r['detail']}")
    print("-" * 78)
    print(f"{passed}/{total} contrôles réussis — taux {rate:.2f} % — {verdict}")
    print(f"Rapport : {REPORT}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())

