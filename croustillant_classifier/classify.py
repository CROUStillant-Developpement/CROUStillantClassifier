"""
Étape 4 — Type d'un plat canonique.

Trois sources, de la plus fiable à la moins fiable :

1. Règles sur le nom (`NAME_RULES`) : peu nombreuses, très précises
   ("café", "camembert", "yaourt", "frites"…).
2. Votes des catégories de menu (`categorie.tpcat`) où le plat a été servi, une
   fois la catégorie ramenée à un type (`CATEGORY_RULES`). Une catégorie vague
   ("A la carte", "Formule panini", "Self") ne vote pas.
3. Le mot de tête du libellé, appris sur les plats déjà votés ("tarte" → …).

Quand les sources se contredisent, le plat part en revue au lieu d'être deviné.
"""

from __future__ import annotations

import collections
import re

from .parse import fold

TYPES = ("ENTREE", "PLAT", "ACCOMPAGNEMENT", "DESSERT", "FROMAGE", "BOISSON", "FORMULE", "AUTRE")


# --------------------------------------------------------------------------- #
# Catégorie de menu → type
# --------------------------------------------------------------------------- #

# Une catégorie qui mélange deux types ("Entrées / desserts") ne vote pas.
_MIXED = re.compile(r"(entree|plat|dessert|fromage|boisson|accompagnement|legume|garniture).*"
                    r"[/&,+-]|\bet\b|\bou\b", re.I)

CATEGORY_RULES: list[tuple[str, str]] = [
    (r".*\b(fermeture|informations?|horaires?|covid|origines?\s+de\s+nos)\b.*", "INFO"),
    (r"(les\s+|1\s+)?(entrees?|hors\s*d.?oeuvres?|crudites?)(\s+(au\s+choix|du\s+jour|\(.*\)))?", "ENTREE"),
    (r"(les\s+|le\s+)?(plats?|plat\s+du\s+jour|plats?\s+du\s+jour|plats?\s+chauds?|plat\s+principal|"
     r"plats?\s+au\s+choix|plat\s+self|plats?\s+cuisines?|plat\s+vegetarien|vegetarien|offre\s+vegetarienne|"
     r"viandes?\s*-\s*poissons?|plat\s+viande\s+ou/?et\s+poisson|grill(ade)?s?|piste\s+traditionnelle|"
     r"chaine\s+(\d\s*:\s*)?traditionnelle|traditionnel(\s+\d)?|burgers?|pizzas?(\s+permanentes)?|"
     r"pates(\s+permanentes)?|sandwich(e)?s?(\s+(chauds?|froids?|maison|permanents?|du\s+moment|du\s+mois|de\s+la\s+semaine))*|"
     r"paninis?(\s+permanents)?|sandwichs?\s*-?\s*paninis?|salades?(\s+de\s+la\s+semaine)?)"
     r"(\s*\(.*\))?", "PLAT"),
    (r"(les\s+)?(accompagnements?|garnitures?|legumes)", "ACCOMPAGNEMENT"),
    (r"(les\s+|nos\s+|les\s+petites\s+|caf\s+)?(desserts?|douceurs|patisseries?(\s+americaines)?|gourmandises|sucres|"
     r"desserts?\s*/\s*(patisseries?|fruits)|desserts?\s+(et|/)\s+patisseries?|dessert\s+patisserie|"
     r"desserts?\s+au\s+choix|compotes\s+yaourts\s+fruit\s+frais|viennoiseries(\s+(ou\s+autres|desserts))?)", "DESSERT"),
    (r"fromages?", "FROMAGE"),
    (r"(les\s+|nos\s+)?boissons?(\s+(chaudes?|froides?|fraiches?))?|nos\s+boissons\s+froides\s+et\s+chaudes", "BOISSON"),
    # variantes numérotées, par salle ou par prix ("1 - hors d'oeuvres", "Entrées 1 point",
    # "2 - plats chauds", "Plats chauds de 3,60€ à 5,30€", "Desserts du jour", "Desserts ( 1 point)")
    (r"(\d\s*-\s*)?(les\s+|1\s+)?(entrees?|hors\s*d.?oeuvres?)"
     r"(\s*(self|brasserie|du\s+jour|au\s+choix|chaudes?|froides?|renommer|\(.*\)|"
     r"\d(\s+ou\s+\d)?\s+points?|[:-]?\s*\d\s+boucliers?))*"
     r"|salades?\s*-?\s*crudites", "ENTREE"),
    (r"(\d\s*-\s*)?(les\s+|le\s+|nos\s+)?(plats?|plat\s+du\s+jour)"
     r"(\s*(du\s+jours?|des\s+jours|du\s+soir|du\s+chef|principaux|vegetariens?|vg|vege|chauds?|cuisines?|"
     r"gourmands|brasserie|self|au\s+tarif\s+social|a\s+emporter|\d|-\s*choix\s+\d|renommer|\(.*\)|"
     r"sous\s+reserve\s+de\s+modification|aux\s+chaines?\s+traditionnell?es|de\s+\d.*))*"
     r"|rez\s+de\s+chaussee\s*:\s*plats\s+du\s+jour|carte\s+du\s+jour\s+au\s+\d+\s*-\s*plats|ru\s+plats|"
     r"(pizzas?|pates)\s+du\s+moment|burgers?\s+maison(\s+au\s+choix)?|maree\s+du\s+jour", "PLAT"),
    (r"(les\s+)?(accompagnements?|garnitures?)(\s+du\s+jour)?|rez\s+de\s+chaussee\s*:\s*garnitures", "ACCOMPAGNEMENT"),
    (r"(\d\s+)?(les\s+|nos\s+)?(desserts?|patisseries?)"
     r"(\s*(du\s+jour|self|brasserie|au\s+choix|renommer|\(.*\)|\d\s+points?))*"
     r"|bar\s+a\s+desserts?|confiseries|viennoiseries?(\s+ht)?|laitages?|laitages?\s+et\s+fruits|"
     r"produits\s+laitiers\s+et\s+desserts", "DESSERT"),
]
_CATEGORY_RULES = [(re.compile(rx), t) for rx, t in CATEGORY_RULES]


def category_type(tpcat: str) -> str | None:
    f = re.sub(r"[^a-z0-9/&,+():\- ]", " ", fold(tpcat))
    f = re.sub(r"\s+", " ", f).strip()
    for rx, t in _CATEGORY_RULES:
        if rx.fullmatch(f):
            return t
    return None


# --------------------------------------------------------------------------- #
# Règles sur le nom (libellé plié, sans accents)
# --------------------------------------------------------------------------- #

_CHEESES = (r"camembert|brie|emmental|comte|cantal|edam|gouda|mimolette|coulommiers|saint\s*paulin|st\s*paulin|"
            r"tomme|reblochon|roquefort|bleu\s+d.auvergne|fourme|munster|morbier|pont\s*l.eveque|carre\s+de\s+l.est|"
            r"chevre|vache\s+qui\s+rit|babybel|kiri|saint\s*nectaire|fromage\s+a\s+la\s+coupe|"
            r"assiette\s+de\s+fromages?|plateau\s+de\s+fromages?|fromages?|portion\s+de\s+fromage|buchette|"
            r"petit\s+suisse|fromage\s+fondu|maroilles|livarot|neufchatel|ossau|beaufort|abondance|feta")
_FRUITS = (r"fruits?|pommes?|poires?|bananes?|oranges?|clementines?|mandarines?|kiwis?|raisins?|peches?|"
           r"nectarines?|abricots?|ananas|pasteque|prunes?|fraises?|framboises?|cerises?|mangues?|litchis?")
_DESSERT_HEADS = (
    r"yaourts?|yogourts?|fromage\s+blanc|compotes?|compotee|mousse\s+au\s+chocolat|"
    r"mousse\s+(chocolat|citron|framboise|aux\s+fruits|fruits?\s+rouges?|mangue|passion|caramel|praline)|"
    r"creme\s+(dessert|caramel|brulee|anglaise|vanille|chocolat|aux\s+oeufs|renversee)|"
    r"ile\s+flottante|riz\s+au\s+lait|semoule\s+au\s+lait|panna\s*cotta|tiramisu|eclairs?|"
    r"choux?\s+a\s+la\s+creme|profiteroles?|donuts?|cookies?|muffins?|brownies?|madeleines?|gaufres?|"
    r"gateaux?|tartelettes?|crumble|clafoutis|far\s+breton|financiers?|mille\s*-?\s*feuilles?|"
    r"paris\s*-?\s*brest|viennoiseries?|pains?\s+au\s+chocolat|pain\s+aux\s+raisins|chaussons?\s+aux\s+pommes|"
    r"macarons?|glaces?|sorbets?|esquimaux?|cones?\s+glaces?|liegeois|coupe\s+glacee|patisseries?|desserts?|"
    r"douceurs?|entremets?|salade\s+de\s+fruits|cafe\s+gourmand|fondant\s+au\s+chocolat|moelleux\s+au\s+chocolat|"
    r"tarte\s+(aux|au|a\s+la)\s+(pommes?|poires?|fraises?|framboises?|abricots?|citron|chocolat|myrtilles?|"
    r"fruits?|figues?|prunes?|peches?|cerises?|mirabelles?|rhubarbe|sucre|flan|normande|amandine|bourdaloue|"
    r"tatin|daim|noix\s+de\s+coco)|"
    r"tarte\s+tatin|cheesecake|cheese\s*cake|crepes?\s+(au\s+)?(sucre|chocolat|nutella|confiture|caramel)|"
    r"past[ea]is\s+de\s+natas?|pateis\s+de\s+natas?|fruit\s+frais|fruits\s+frais|fruits?\s+de\s+saison|corbeille\s+de\s+fruits|pruneaux")
NAME_RULES: list[tuple[str, str]] = [
    # desserts : têtes non ambiguës (n'importe quelle suite), fruits seuls, et quelques têtes ambiguës
    # seulement avec une suite sucrée ("Flan pâtissier" oui, "Flan de légumes" non)
    (rf"({_DESSERT_HEADS})([\s/,].*)?"
     rf"|({_FRUITS})(\s+(bio|frais|fraiches?|au\s+choix|du\s+jour|entieres?|de\s+saison|ou\s+.*|/.*|,.*))*"
     r"|(flan|beignets?|cakes?|croissants?|brioches?|crepes?)(\s+(nature|sucre|patissier|vanille|chocolat|"
     r"au\s+chocolat|a\s+la\s+vanille|aux\s+pommes|aux\s+fruits|confiture|nutella|au\s+beurre|pur\s+beurre|"
     r"aux\s+pepites\s+de\s+chocolat|au\s+citron|marbre|breton|framboise))*", "DESSERT"),
    # boissons
    # "thé" plié devient "the" : seul ou avec un parfum, jamais suivi de n'importe quoi
    (r"the(\s+(vert|noir|menthe|a\s+la\s+menthe|glace|nature|aromatise|citron|peche|earl\s+grey|infusion))*"
     r"(\s*(,|ou)\s+.*)?", "BOISSON"),
    # têtes sans ambiguïté : n'importe quelle suite
    (r"(eau|coca|pepsi|orangina|ice\s*tea|fuze\s*tea|fanta|sprite|oasis|schweppes|perrier|evian|vittel|"
     r"cristaline|sodas?|boissons?|limonade|red\s*bull|monster|capri\s*sun|lipton|tropico|minute\s+maid)"
     r"(\s+.*)?", "BOISSON"),
    # têtes ambiguës ("Canette rôtie", "Jus de couscous", "Cappuccino de petits pois") :
    # seulement avec une suite de boisson
    (r"(cafe|chocolat\s+chaud|cappuccino|expresso|espresso|latte|infusion|tisane|nectar|smoothies?|"
     r"milk\s*shakes?|jus|sirop|lait|canettes?)"
     r"(\s+(\d+\s*(cl|ml|l)|au\s+lait|creme|allonge|noisette|long|court|serre|decafeine|double|grand|petit|"
     r"bio|nature|vanille|caramel|frais|presse|maison|glace|aromatise|chaud|froid|de\s+fruits?|d.orange|"
     r"de\s+pommes?|de\s+raisin|d.ananas|de\s+tomate|multifruits?|de\s+(menthe|grenadine|fraise|citron|peche)|"
     r"a\s+la\s+(menthe|grenadine|fraise)|banane|fraise|fruits\s+rouges|mangue|soda|coca|en\s+bouteille|"
     r"bouteille|canette|orange|pomme|abricot|ananas|exotique|de\s+saison|du\s+jour|cacao))*"
     r"(\s*(,|ou|/|et)\s+.*)?", "BOISSON"),
    # fromages seuls
    (rf"({_CHEESES})(\s+(aop|aoc|bio|fermier|affine|du\s+jour|au\s+choix))?"
     rf"(\s*(ou|/|,)\s*({_CHEESES})(\s+(aop|bio|fermier|affine))?)*", "FROMAGE"),
    # plats décidés à la main (choix éditorial, prioritaire sur les catégories)
    # "Raclette" seule est le plat (servie en plat dans 100 % des menus), pas le fromage
    (r"(ratatouille|raclette)(\s+(maison|bio|nicoise|provencale|savoyarde))*", "PLAT"),
    # accompagnements
    (r"(frites?|potatoes|pommes?\s+(de\s+terre\s+)?(vapeur|sautees?|rissolees?|noisettes?|frites|dauphines?|"
     r"grenailles?|campagnardes?|paillasson)|pommes\s+de\s+terre|puree|gratin\s+dauphinois|"
     r"riz|riz\s+pilaf|riz\s+cantonais|semoule|boulgour|ble|quinoa|pates|coquillettes|penne|fusill?i|"
     r"spaghetti|tagliatelles?|torsades?|macaronis?|tortis?|lentilles|haricots\s+(verts?|blancs?|rouges?|beurre)|"
     r"flageolets|petits?\s+pois|carottes(\s+vichy)?|brocolis?|chou\s*-?\s*fleur|epinards|courgettes|"
     r"poelee\s+de\s+legumes|legumes(\s+(vapeur|du\s+jour|de\s+saison|verts|grilles|sautes))?|"
     r"jardiniere|haricots|garnitures?|accompagnements?)"
     r"(\s+(bio|vapeur|persillee?s?|au\s+beurre|nature|sautees?|a\s+l.ail|aux\s+herbes|basmati|"
     r"thai|complet|pilaf|parfume|provencale|braises?|rotis?|glaces?|a\s+la\s+creme))*", "ACCOMPAGNEMENT"),
    # note sur les garnitures servies avec le plat : "Accompagnés de riz, grains et rougails"
    (r"(accompagne(e|s|es)?|servie?s?)\s+(de|d'|avec)\s+.*", "ACCOMPAGNEMENT"),
    # entrées
    (r"(potage|soupe|veloute|creme\s+de\s+(legumes|potiron|potimarron|courges?|butternut|poireaux|champignons|carottes|tomates?)|gaspacho|"
     r"crudites|carottes\s+rapees|celeri\s+remoulade|betteraves?(\s+vinaigrette)?|taboule|"
     r"salade\s+(verte|composee|de\s+(tomates?|concombres?|lentilles|pommes\s+de\s+terre|riz|pates|ble|"
     r"chou|carottes|betteraves?|haricots|pois\s+chiches|museau|boulgour|quinoa|mais))|"
     r"oeufs?\s+(mayo|mayonnaise|durs?)|terrine|pate\s+(de\s+(campagne|foie|lapin|volaille|canard)|en\s+croute)|"
     r"rillettes|saucisson|jambon\s+cru|museau|macedoine|avocat|pamplemousse|melon|radis|concombres?|"
     r"tomates?\s+(vinaigrette|mozzarella)|nems?|samoussas?|accras?|"
     r"entrees?|hors\s+d.oeuvres?|charcuterie|assiette\s+de\s+charcuterie)(\s+.*)?", "ENTREE"),
]
_NAME_RULES = [(re.compile(rx), t) for rx, t in NAME_RULES]

# Têtes de dessert qui existent aussi en version salée ("Crumble de légumes au chèvre",
# "Clafoutis salé aux poireaux", "Tartelette forestière") : avec un ingrédient salé, c'est un plat
# (servi en entrée, il le devient ce jour-là, voir OCCURRENCE_OVERRIDES). Pas "gâteau" ni "patate
# douce" : "Gâteau au fromage", "Gâteau de patate douce" sont des desserts.
_SAVOURY_HEADS = re.compile(
    r"(crumbles?|clafoutis|tartes?|tartelettes?|cakes?|muffins?|madeleines?|financiers?|"
    r"mille\s*-?\s*feuilles?|creme\s+brulee)\b")
_SAVOURY = re.compile(
    # "salé" mais pas "caramel (au beurre) salé"
    r"\b((?<!beurre\s)(?<!caramel\s)salee?|legumes?|courgettes?|poireaux?|potirons?|potimarrons?|butternut|courges?|"
    r"brocolis?|epinards?|tomates?|champignons?|forestiere|oignons?|poivrons?|aubergines?|asperges?|"
    r"endives?|fenouil|petits?\s+pois|chevre|camembert|emmental|comte|roquefort|"
    r"maroilles|mozzarella|feta|reblochon|comtoise|fromages?(?!\s+blanc)|saumon|thon|poulet|volaille|"
    r"jambon|lardons?|chorizo|boeuf|viande|poissons?|crevettes?|surimi|foie\s+gras|olives?)\b")


def name_type(label: str) -> str | None:
    f = fold(label)
    # article suivi d'une espace : sans elle, "Légumes" devenait "gumes" et "Lentilles" "ntilles"
    f = re.sub(r"^(\d+\s+|(un|une|le|la|les)\s+|l'\s*|(divers|diverses|assortiment\s+de|assortiment\s+d'|"
               r"selection\s+de|choix\s+de)\s+)+", "", f)
    f = re.sub(r"[^a-z0-9' /,]", " ", f)
    f = re.sub(r"\s+", " ", f).strip()
    if _SAVOURY_HEADS.match(f) and _SAVOURY.search(f):
        return "PLAT"
    if re.match(r"(pommes?\s+de\s+terre|fruits?\s+de\s+mer)\b", f):   # pas des desserts
        rules = [(rx, t) for rx, t in _NAME_RULES if t != "DESSERT"]
    else:
        rules = _NAME_RULES
    for rx, t in rules:
        if rx.fullmatch(f):
            return t
    return None


# --------------------------------------------------------------------------- #
# Indices faibles sur le nom (dernier recours avant "AUTRE")
# --------------------------------------------------------------------------- #

# Beaucoup de plats ne sont servis qu'une fois, sous une catégorie vague ("Menu conseil", "Self",
# "Stand 2"), avec un libellé trop libre pour une règle de nom ("Tortelini à la crème",
# "Poêlée de carottes miel et cumin"). Ces indices proposent un type plutôt que "AUTRE", mais
# le plat reste à revoir : ils ne passent qu'après les règles de nom, la section, les menus et
# le mot de tête.

_PROTEIN = (r"poulet|dinde|volailles?|boeuf|veau|porc|agneau|canard|canette|magret|coquelet|lapin|jambon|"
            r"lardons?|chorizo|saucisses?|merguez|chipolatas?|steak|escalopes?|viande|poissons?|colin|lieu|"
            r"merlus?|cabillaud|saumon|thon|hoki|aiglefin|limande|daurade|dorade|tilapia|calamars?|crevettes?|"
            r"moules|surimi|boulettes?|nuggets?|tenders|kebab|petit\s+sale|tofu|tofou|seitan|pintades?|"
            r"rougets?|encornets?|poulpes?|seiches?|gigolettes?|cerf|sanglier|chevreuil")
_PASTA = (r"pates?|torsades?|tortis?|fusill?is?|pennes?|penn|tagl?i?a?tell?es?|coquill?ettes?|spaghettis?|"
          r"macaronis?|pepinettes?|coudes|tort+ell?in+is?|tortel+in+is?|ravioles?|raviolis?|capp?ell?ett?is?|"
          r"agnolottis?|gnocchis?|lasagnes?|cann?e?l+oni?s?|nouilles?|crozets?|orecchiettes?|farfalles?")
_HINT_RULES: list[tuple[str, str]] = [
    # boissons ("Smoothie au lait d'amandes", "Jus végétal", "Jus de fruit frais maison le velvet")
    (r"(smoothies?|jus\s+(de\s+fruits?|vegetal|frais|presse)|milk\s*shakes?)\b.*", "BOISSON"),
    # desserts sans ambiguïté, quelle que soit la suite ("macatia" : pâtisserie réunionnaise)
    (r"(pann?a\s*cotta|panacotta|pouding|puddings?|religieuses?|madel?aines?|liegeois|melba|tiramisu|"
     r"entremets?|cadre|dome|roule\s+aux\s+fruits|flan\s+(patissier|entremet|gelifie)|"
     r"creme\s+(liegeoise|mr|au\s+chocolat|chocolat|vanille|caramel|dessert)|pains?\s+(au\s+)?chocolat|"
     r"abricot\s+melba|banane\s+chocolat|vaille\s+caramel|nutella|confiture|bonbons(?!\s+piments?)|"
     r"(mini\s+)?donuts?|(mini\s+)?beignets?\s*/\s*donuts?)\b.*|.*\b(macatias?|meringues?)\b.*", "DESSERT"),
    (r"(st|saint)\s+marcell?in\b.*", "FROMAGE"),
    # charcuterie et assortiments froids, avant les viandes ("Jambon blanc", "Duo nem et samoussa")
    (r"(jambon\s+(sec|cru|blanc)|duos?\s+(de\s+)?nems?|artichaut|demi\s+pomelos|1/2\s+oeuf|samoss?as?|"
     r"samoussas?|bonbons\s+piments?|bouchons|buffet\s+d\s*'?\s*entrees|oeufs?\s+salade)\b.*", "ENTREE"),
    # pâtisseries avec une garniture sucrée ("Tarte pomme amande", "Beignets chocolat", "Tarte choc")
    (r"(tartes?|tartelettes?|gateaux?|cakes?|beignets?|crepes?|gaufres?|muffins?|cookies?|brownies?|"
     r"feuillete|chaussons?|clafoutis?|buches?|buchettes?|verrines?|roulee?s?|sables?)\b.*\b(chocolats?|choc|choco|gianduja|ganache|marrons?|agrumes|sucree|caramel|vanille|citron|coco|pommes?|poires?|"
     r"abricots?|framboises?|frampboise|fraises?|bananes?|mandarines?|passion|praline|meringuee|amandes?|peches?|"
     r"fruits?|cerises?|myrtilles?|nutella|sucre|confiture|pepites|speculoos|ttain|tatin|donuts?)\b.*",
     "DESSERT"),
    # pâtes cuisinées : avec une sauce, une garniture ou une préparation, c'est le plat
    # ("Pâtes sauce carbonara", "Tortelini à la crème"), seules c'est une garniture (plus bas)
    (rf"(demi\s+)?({_PASTA})\b.*\b(sauce|sce|au|aux|a\s+la|a\s+l|al|alla|facon|bolo\w*|"
     r"carbo\w*|pesto|creme|cremes|fromages?|farcie?s?|chevre|ricotta|parmesan|gorgonzola|brie|"
     rf"emmental|champignons?|arr?abb?iat+a|napolitaine|forestiere|curry|ragout|{_PROTEIN})\b.*"
     r"|(lasagnes?|cann?e?l+oni?s?)\b.*", "PLAT"),
    # sandwichs, box, pizzas, tartes salées, snacks ("Edition limitée : le montréal" : sandwich du mois)
    (r"((past|pasta)\s+)?box\b.*|editions?\s+limit\w*\b.*|(petits?\s+)?bocaux\b.*|boite\s+a\s+pates?\b.*|"
     r"(baguettes?|demi\s+baguette|pain\s+(?!grille|est\b|supplementaire|compris|\d)\w+|tartines?|wraps?|"
     r"bagu?les?|bagels?|sodebo|"
     r"demi\s+paninis?|paninis?|focc?acc?ia|fougasse|ciabatta|bao|banh\s+mi|h?a?m?burgers?|cheese\s*burgers?|pinsa|vol\s+au\s+vent|crousburger|hot\s*dogs?|"
     r"kebab|doner|tacos|faluche|bretzel|croques?|sandwich\w*|viennois\s+\w+|bruc?s?c?hett?a|flam|"
     r"flamm?e?n?k\w+|tare?t?\s+flambee|pizzas?|calzone|quiches?|tourtes?|tresse|feuillete|feuillette|"
     r"crossant|croissant\s+fromage|malicette|moricette|feuilletes|brick|bricks?|arancini|toast|chaussons?|"
     r"croustillant|ficelle|crepes?\s+(salee|au\s+fromage|fromage|jambon|champignons?|complete|oeuf|chevre|"
     r"emmental|saumon|thon|poulet|volaille|forestiere|savoyarde|raclette|(aux\s+)?champign\w*)|pancakes?\s+\w+|poke|bowl|carnebo?wl|"
     r"sticks?\s+de\s+mozzarella|tartes?\s+(aux\s+leg|leg|en\s+bande|med\w*|meridional\w*|flambee|au\s+choix|"
     r"provencale)|"
     r"arte\s+courgettes)\b.*", "PLAT"),
    # viandes, poissons, plats mijotés et plats du monde
    (rf"(1/2\s+|demi\s+)?({_PROTEIN}|(duo|trio)\s+de\s+({_PROTEIN})|hauts?\s+de\s+cuisses?|mijote\w*|ecalope|escaloppe|cuise|cuisses?|haut\s+de\s+cuisse|pill?ons?|ailes|wings|"
     r"echine|travers|rib.?s|basse\s+cote|hampe|bavette|faux\s+filet|entrecote|pave|filet|filete|panne|"
     r"poison|cordon|corbon|cervelas|knacks?|knakis?|chipos?|mergez|andouill?ett?e|diots?|godiveau|"
     r"boudin|galopin|normandin|emince|emincee|emine|saute|fricasse|fricassee|civet|navarin|blanquette|"
     r"bourguignon|goulash|strogonoff|stroganoff|colombo|tajine|couscous|paella|chili|curry|carr?[iy]|"
     r"blanc\s+de\s+(poulet|dinde|volaille)|aigle\s+fin|orgetto|"
     r"korma|dh?a+[hl]+|dale|maffe|mafe|biryani|pad\s+thai|wok|whok|work|feijoada|bigos|rougaille|"
     r"romazz?ava|garam\s*massala|garamassala|masala|massala|viennoise|poutine|shepherd\w*|hachi|hachis|parmentier|moussaka|brandade|"
     r"choucroute|\w+flett?e|tartifelette|croutes?|mujaddara|kos[hb]ari|coucous|bisteu|jam\s*balaya|koshari|stamppot|feijoada|falafel\w*|"
     r"falafette|galettes?|galeette|aiguil\w*|auguil\w*|panee|egren\w*|egrain\w*|tofu|tofou|seitan|"
     r"omel+e?t+e|oeufs?\s+(brouilles|(mollets?\s+)?florentine)|fajidas|faritas|chik.n|chicke|grignottes?|"
     r"grill\s+wings|beignets?\s+de\s+(poisson|calamars?|crevettes?)|calmar|moules|tchouthouka|humitas|"
     r"orloff|chou\s+farci|petit\s+sale|rib|(ble|cereales?)\s+(\w+\s+)?panee?s?|panier\s+de\s+ble|"
     r"aile\s+de\s+raie|coeur\s+de\s+merlu|demi\s+lune\s+de\s+saumon|meru|boucane|flan\s+(au|de)\s+\w+|"
     r"beignets?\s+au\s+fromage|knak|fich.n\s+chips|sauerkrau\w*\s+kuchen|lauchtarte|bibeleskas|"
     r"francesinha|francsinha|patatje\s+oorlog|one\s+pot|carre\s+oriental|tagaliatelle|frito\s+mist?r?o)\b.*",
     "PLAT"),
    (r"(?!(sauce|sce)\b).*\bkebabs?\b.*", "PLAT"),
    # entrées
    (r"(salade|salde|assiette\s+(de|anglaise)|carottes?\s+rapees?|carotte\s+rape|celeri|concombres?|"
     r"houmous|guacamole|tzatziki|mechouiya|radis|radi\s+s|pomelos|pamplemousse|bisque|soupe|veloute|potage|"
     r"bouillon|gaspa\w*|insalata|choux?\s+rouge\s+caesar|pickles|terrine|pete\s+de\s+foie|"
     r"rosette|coppa|tomates?\s+(vinaigre\w*|confit\w*|tandoori)|endives\s+aux\s+noix|coleslaw|foie\s+gras|"
     r"roulee?s?\s+(de\s+|d\s*'\s*)|verrines?\s+(de\s+|d\s*'\s*))\b.*", "ENTREE"),
    # garnitures : légumes, céréales, féculents
    (r"(riz|rizotto|risotto|boulgh?our|bouglh?our|fondue?\s+de\s+poireaux|pourgouri|ble|ebly|semoules?|quinoa|polenta|cereales?|lentilles?|"
     r"lentille|pois\s+chiches?|pois|haricots?|flageolets?|feves|petits?\s+pois\w*|carott?es?|carootes|"
     r"brocolis?|choux?(\s*-?\s*fleurs?|\s+fler|\s+de\s+bruxelles|\s+blanc|\s+rouge)?|chous|epinards?|"
     r"endives?|fenouil|poireaux?|navets?|panais|butternut|potiron|courges?|courgettes?|celeri|blettes|"
     r"aubergines?|poivrons?|legumes?|llegumes|leg|brunoise|bationniere|batonn?iere|jardiniere|"
     r"poe?l+ee|poellee|julienne|tian|gratin|purees?|ecrase|ecraser|pommes?\s+de\s+terre|pommede|pdt|"
     r"p\s+de\s+terre|pommes\s+\w+|grenailles|frites?|wedges|potatoes|rostis?|feculents?|graines|"
     r"(duos?|trio)\s+(de\s+)?(legumes|choux?|carottes|haricots|brocolis|cereales|riz|pates|ble|pommes)|"
     r"divers\s+legumes|banane\s+frite|panisse|casserole\s+de\s+flageolets?|"
     r"embeurree|demi\s+epi\s+de\s+mais|mais|edamame|edamane|shitake|egrene\s+de\s+legumes|melange\s+de|"
     rf"torsettes|{_PASTA})\b.*", "ACCOMPAGNEMENT"),
    # dernier recours : un nom inconnu « au/à la/aux » viande ou poisson est un plat ("Perle au saumon")
    (rf"[a-z']+(\s+[a-z']+)?\s+(au|aux|a\s+la|a\s+l|de|d\s*')\s*({_PROTEIN})\b.*", "PLAT"),
]
_HINT = [(re.compile(rx), t) for rx, t in _HINT_RULES]
_PROTEIN_RX = re.compile(rf"\b({_PROTEIN})\b")
# listes d'ingrédients mal découpées : "(lardons, crème, farine)", "Thon, échalotte, lait, farine, ail"
_INGREDIENTS = re.compile(r"\b(farine|concentre|tomate\s+pelee|bouillon|huile)\b")


def hint_type(label: str) -> str | None:
    """Type suggéré par un indice faible du nom, ou None (voir `_HINT_RULES`)."""
    f = fold(label).strip()
    if f.startswith("(") or (f.count(",") >= 3 and _INGREDIENTS.search(f)):
        return None
    if re.match(r"\s*p[aâ]t[ée]\b", label.lower()) and not label.lower().lstrip().startswith(("pâte", "pate")):
        return "ENTREE"                                    # "Pâté forestier" (plié, "pâté" devient "pate")
    f = re.sub(r"^(\d+\s+|1/2\s+|(un|une|le|la|les)\s+|l'\s*|assortiment\s+(de\s+|d'\s*)|suivi\s+(de\s+|d'\s*)|"
               r"(vgl?|vegie|veggie|bio|sdj|puis)(\s*:\s*|\s+))+", "", f)
    f = re.sub(r"[^a-z0-9' /,]", " ", f)
    f = re.sub(r"\bsans\s+\w+", " ", f)                    # "Lentilles sans lardons" n'a pas de viande
    f = re.sub(r"\s+", " ", f).strip()
    if not f:
        return None
    if _SAVOURY_HEADS.match(f) and _SAVOURY.search(f):
        return "PLAT"
    for rx, t in _HINT:
        if rx.fullmatch(f):
            # une garniture avec une viande ou un poisson est un plat complet
            # ("Riz aux champignons, poulet sauce aigre-douce")
            if t == "ACCOMPAGNEMENT" and _PROTEIN_RX.search(f):
                return "PLAT"
            return t
    return None


_HEAD_SKIP = {"le", "la", "les", "l", "un", "une", "d", "de", "du", "ou", "et", "divers", "diverses",
              "assortiment", "selection", "choix", "au", "nos", "notre"}


def head(label: str) -> str:
    """Premier mot significatif, au singulier : "Sandwichs froids" → "sandwich"."""
    toks = [t for t in re.findall(r"[a-z]+", fold(label)) if t not in _HEAD_SKIP]
    if not toks:
        return ""
    t = toks[0]
    return t[:-1] if len(t) > 3 and t[-1] in "sx" and not t.endswith(("ss", "us", "is")) else t


# --------------------------------------------------------------------------- #
# Décision
# --------------------------------------------------------------------------- #

def decide(votes: collections.Counter, by_name: str | None, by_head: str | None,
           section_hint: str | None, by_hint: str | None = None) -> tuple[str, float, str, list[str]]:
    """Renvoie (type, confiance, source, raisons de revue)."""
    review: list[str] = []
    total = sum(v for k, v in votes.items() if k != "INFO")
    top, top_v = next(((k, v) for k, v in votes.most_common() if k != "INFO"), (None, 0))
    share = top_v / total if total else 0.0
    info_share = votes.get("INFO", 0) / max(sum(votes.values()), 1)

    if info_share >= 0.5:
        review.append("served_in_info_category")
        if info_share >= 0.8 and not by_name:
            # "France" sous "Origines de nos viandes du jour" : une information, pas un plat
            return "INFO", round(info_share, 2), "menus", review

    if section_hint == "FORMULE":
        return "FORMULE", 0.95, "section", review

    if by_name:
        if top and share >= 0.6 and top != by_name and total >= 3:
            # le nom et les menus se contredisent : le nom gagne, mais on vérifie
            review.append(f"name={by_name}_vs_menus={top}({share:.0%})")
            return by_name, 0.6, "name", review
        return by_name, 0.97, "name", review

    if section_hint and section_hint in TYPES:
        if top and share >= 0.6 and top != section_hint and total >= 3:
            review.append(f"prefix={section_hint}_vs_menus={top}({share:.0%})")
        return section_hint, 0.9, "section", review

    if top and total >= 2 and share >= 0.75:
        conf = min(0.95, 0.6 + 0.35 * share * min(total, 20) / 20)
        if by_head and by_head != top:
            review.append(f"menus={top}_vs_head={by_head}")
            conf -= 0.2
        elif by_head == top:
            conf = min(0.95, conf + 0.15)
        return top, round(conf, 2), "menus", review

    if by_head:
        if top and top != by_head and share >= 0.5:
            review.append(f"head={by_head}_vs_menus={top}({share:.0%})")
            return by_head, 0.5, "head", review
        return by_head, 0.75, "head", review

    if by_hint:
        # indice faible du nom : on propose un type plutôt que "AUTRE", mais on vérifie
        if top and top != by_hint and share >= 0.5:
            review.append(f"hint={by_hint}_vs_menus={top}({share:.0%})")
        else:
            review.append(f"hint={by_hint}")
        return by_hint, 0.45, "hint", review

    if top:
        review.append(f"weak_menus={top}({share:.0%},{total:g})")
        return top, round(0.4 * share, 2), "menus", review

    review.append("no_signal")
    return "AUTRE", 0.0, "none", review
