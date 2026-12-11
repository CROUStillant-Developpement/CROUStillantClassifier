"""
Rattrapage en base après un ajout de règles qui ne change pas les clés (pas de nouvelle VERSION).

Lit la base en lecture seule et écrit un script SQL à relire, puis à exécuter à la main :

    python -m tools.fix_types                     # base du .env → out/003_fix_types.sql
    psql "$DSN" -f out/003_fix_types.sql

Deux corrections, les mêmes que ferait le worker en réanalysant :

1. Plats canoniques restés en AUTRE (hors revue humaine) qu'une règle sait maintenant typer : type,
   confiance, source et revue recalculés comme à l'ingestion (votes des catégories où ils sont servis).
2. Libellés analysés comme des plats que le parseur reconnaît maintenant comme des informations
   ("Salle fermée", "(viandes origine France)", "Gluten, moutarde") : PLAT_ANALYSE passe en INFO ou
   ALLERGENS, leurs composants sont retirés et les plats canoniques devenus orphelins supprimés.

Chaque UPDATE / DELETE garde sa condition d'origine (TYPE_PLAT = 'AUTRE', NATURE = 'DISH') : un plat
corrigé à la main entre la génération et l'exécution n'est pas écrasé.
"""

import argparse
import collections
import sys
from pathlib import Path

from croustillant_classifier.analyzer import Classifier
from croustillant_classifier.classify import category_type, decide, head, hint_type, name_type
from croustillant_classifier.parse import KIND_DISH, parse

from .load_db import connect

OUT = Path("out/003_fix_types.sql")


def lit(v) -> str:
    if v is None:
        return "NULL"
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, list):
        return f"ARRAY[{', '.join(lit(x) for x in v)}]::{'SMALLINT' if v and isinstance(v[0], int) else 'VARCHAR'}[]" \
            if v else "NULL"
    return "'" + str(v).replace("'", "''") + "'"


def comment(text: str) -> str:
    return " ".join(str(text).split())[:120]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    clf = Classifier()
    conn = connect(args.dsn)
    conn.set_session(readonly=True)
    cur = conn.cursor()

    # 1. plats canoniques en AUTRE, avec les catégories où ils ont été servis
    cur.execute("""
        SELECT PC.IDPC, PC.LIBELLE, PC.SOURCE, PCO.PLATID, PCO.ORDRE, PA.INDICE_SECTION,
               (SELECT COUNT(*) FROM PLAT_COMPOSANT X WHERE X.PLATID = PCO.PLATID) AS NB_COMPOSANTS,
               C.TPCAT, COUNT(*) AS N
        FROM PLAT_CANONIQUE PC
        LEFT JOIN PLAT_COMPOSANT PCO ON PCO.IDPC = PC.IDPC
        LEFT JOIN PLAT_ANALYSE PA ON PA.PLATID = PCO.PLATID
        LEFT JOIN COMPOSITION CO ON CO.PLATID = PCO.PLATID
        LEFT JOIN CATEGORIE C ON C.CATID = CO.CATID
        WHERE PC.TYPE_PLAT = 'AUTRE' AND PC.SOURCE <> 'humain'
        GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
    """)
    autre: dict[int, dict] = {}
    for idpc, label, source, platid, ordre, section, nb, tpcat, n in cur.fetchall():
        d = autre.setdefault(idpc, {"label": label, "source": source, "votes": collections.Counter(),
                                    "section": None, "platids": set()})
        if platid is not None:
            d["platids"].add(platid)
        if ordre == 0 and section:
            d["section"] = section
        if tpcat and (t := category_type(tpcat)):
            d["votes"][t] += n if nb == 1 else 0.5 * n

    retype = []
    for idpc, d in autre.items():
        lab = d["label"]
        t, conf, src, review = decide(d["votes"], name_type(lab), clf.head_rules.get(head(lab)),
                                      d["section"], hint_type(lab))
        # seulement ce qu'apporte le nom : les votes des menus existaient déjà quand le plat est resté
        # en AUTRE ("Armistice", "Option" sous "Plats"), et un AUTRE choisi par le LLM ("Wraps, barres
        # chocolatées") ne cède qu'à une règle de nom précise
        if t in ("AUTRE", "INFO") or src not in ("name", "hint", "head") or ("llm" in d["source"] and src != "name"):
            continue
        a_revoir = bool(review) or src in ("head", "none", "hint")
        retype.append((idpc, lab, d["source"], t, conf, src, a_revoir, review))

    # 2. libellés analysés comme plats qui sont en fait des informations
    cur.execute("""
        SELECT P.PLATID, P.LIBELLE, ARRAY_AGG(PCO.IDPC) FILTER (WHERE PCO.IDPC IS NOT NULL)
        FROM PLAT_ANALYSE PA
        JOIN PLAT P ON P.PLATID = PA.PLATID
        LEFT JOIN PLAT_COMPOSANT PCO ON PCO.PLATID = PA.PLATID
        WHERE PA.NATURE = 'DISH'
        GROUP BY 1, 2
    """)
    not_dish = []
    for platid, raw, idpcs in cur.fetchall():
        p = parse(raw or "")
        if p.kind != KIND_DISH:
            not_dish.append((platid, raw, p, idpcs or []))
    conn.close()

    retyped = {r[0] for r in retype}
    lines = [
        "-- Généré par tools/fix_types.py — relire avant d'exécuter.",
        f"-- {len(retype)} plats canoniques AUTRE retypés, {len(not_dish)} libellés qui ne sont pas des plats.",
        "\\set ON_ERROR_STOP on",
        "BEGIN;",
        "",
        "-- 1. Plats canoniques restés en AUTRE",
    ]
    for idpc, lab, old_src, t, conf, src, a_revoir, review in sorted(retype, key=lambda r: (r[3], r[1])):
        lines.append(f"-- {t:<14} {comment(lab)}  [{src}{', à revoir' if a_revoir else ''}]")
        lines.append(
            f"UPDATE PLAT_CANONIQUE SET TYPE_PLAT = {lit(t)}, CONFIANCE = {conf!r}, SOURCE = {lit(src)}, "
            f"A_REVOIR = {lit(a_revoir)}, REVUE = {lit(review)}, MIS_A_JOUR = CURRENT_TIMESTAMP "
            f"WHERE IDPC = {idpc} AND TYPE_PLAT = 'AUTRE' AND SOURCE <> 'humain';")

    lines += ["", "-- 2. Libellés qui ne sont pas des plats"]
    orphans: set[int] = set()
    for platid, raw, p, idpcs in sorted(not_dish, key=lambda r: (r[2].kind, r[2].info_kind or "", r[1])):
        lines.append(f"-- {p.kind} {p.info_kind or ''}: {comment(raw)}")
        if p.kind == "ALLERGENS":
            set_ = f"NATURE = 'ALLERGENS', TYPE_INFO = NULL, LIBELLE_NET = NULL, ALLERGENES = {lit(p.allergen_ids)}"
        else:
            set_ = f"NATURE = {lit(p.kind)}, TYPE_INFO = {lit(p.info_kind)}, LIBELLE_NET = {lit(p.name or None)}"
        lines.append(f"UPDATE PLAT_ANALYSE SET {set_}, TRAITE_LE = CURRENT_TIMESTAMP "
                     f"WHERE PLATID = {platid} AND NATURE = 'DISH';")
        lines.append(f"DELETE FROM PLAT_COMPOSANT WHERE PLATID = {platid} "
                     f"AND EXISTS (SELECT 1 FROM PLAT_ANALYSE WHERE PLATID = {platid} AND NATURE <> 'DISH');")
        orphans |= set(idpcs) - retyped
    if orphans:
        lines += ["", "-- plats canoniques qui ne sont plus servis nulle part (hors revue humaine)",
                  f"DELETE FROM PLAT_CANONIQUE PC WHERE PC.IDPC IN ({', '.join(map(str, sorted(orphans)))}) "
                  "AND PC.SOURCE <> 'humain' AND NOT EXISTS (SELECT 1 FROM PLAT_COMPOSANT X WHERE X.IDPC = PC.IDPC);"]
    lines += ["", "COMMIT;", ""]

    out = Path(args.out)
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    by_type = collections.Counter(r[3] for r in retype)
    by_kind = collections.Counter(f"{r[2].kind} {r[2].info_kind or ''}".strip() for r in not_dish)
    print(f"{len(retype)} plats AUTRE retypés : {dict(by_type)}")
    print(f"{len(not_dish)} libellés qui ne sont pas des plats : {dict(by_kind)}")
    print(f"{len(orphans)} plats canoniques candidats à la suppression")
    print(f"→ {out}")


if __name__ == "__main__":
    main()
