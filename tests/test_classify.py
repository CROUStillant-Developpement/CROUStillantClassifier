import collections

import pytest

from croustillant_classifier.classify import (
    category_type,
    decide,
    head,
    hint_type,
    name_type,
)


@pytest.mark.parametrize("cat, t", [
    ("Entrées", "ENTREE"), ("Entrees", "ENTREE"), ("Entrée", "ENTREE"), ("1 entrée au choix", "ENTREE"),
    ("Plats", "PLAT"), ("Plat végétarien", "PLAT"), ("Plat du jour (formule étudiante)", "PLAT"),
    ("Accompagnements", "ACCOMPAGNEMENT"), ("Garnitures", "ACCOMPAGNEMENT"),
    ("Desserts", "DESSERT"), ("Pâtisseries", "DESSERT"), ("Compotes  yaourts    fruit frais", "DESSERT"),
    ("Fromages", "FROMAGE"), ("Boissons chaudes", "BOISSON"),
    ("Fermeture", "INFO"), ("Origines de nos viandes du jour", "INFO"),
    # catégories vagues ou mélangées : pas de vote
    ("A la carte", None), ("Formule panini", None), ("Entrées / desserts", None), ("Fromage/dessert", None),
    ("Menu midi", None), ("Self", None),
    # variantes numérotées, par salle ou par prix
    ("1 - hors d'oeuvres", "ENTREE"), ("Entrees 1 point", "ENTREE"), ("Entrées : 2 boucliers", "ENTREE"),
    ("Salades - crudités", "ENTREE"), ("2 - plats chauds", "PLAT"), ("Plats chauds de 3,60€ à 5,30€", "PLAT"),
    ("Plat du jour - choix 2", "PLAT"), ("Rez de chaussée : plats du jour", "PLAT"), ("Sandwich du mois", "PLAT"),
    ("Rez de chaussée : garnitures", "ACCOMPAGNEMENT"), ("Desserts du jour", "DESSERT"),
    ("Desserts ( 1 point)", "DESSERT"), ("1 dessert au choix", "DESSERT"), ("Viennoiseries ht", "DESSERT"),
    ("Les plats du jour et garnitures", None), ("Desserts et autres", None),
])
def test_category_type(cat, t):
    assert category_type(cat) == t


@pytest.mark.parametrize("label, t", [
    ("Café", "BOISSON"), ("Eau plate 50 cl", "BOISSON"), ("Diverses boissons", "BOISSON"),
    ("Camembert", "FROMAGE"), ("Brie ou comté", "FROMAGE"), ("Saint nectaire ou mimolette", "FROMAGE"),
    ("Fromage ou jambon de dinde fromage", None), ("Thé vert", "BOISSON"), ("Thé, café ou chocolat", "BOISSON"),
    ("The cafeteria is closed tuesday", None),
    ("Canette rôtie sauce poivre vert", None), ("Jus de couscous", None), ("Cappuccino de petits pois", None),
    ("Sirop d'érable", None), ("Canette 33cl", "BOISSON"), ("Jus d'orange pressé", "BOISSON"),
    ("Café au lait", "BOISSON"), ("Cappuccino", "BOISSON"), ("Coca cola zéro 33 cl", "BOISSON"),
    ("Yaourt nature", "DESSERT"), ("1 compote", "DESSERT"), ("Pomme", "DESSERT"),
    ("Tarte aux pommes", "DESSERT"), ("Pain au chocolat/croissant", "DESSERT"), ("Café gourmand", "DESSERT"), ("Flan pâtissier", "DESSERT"),
    ("Ratatouille", "PLAT"), ("Frites", "ACCOMPAGNEMENT"), ("Riz basmati", "ACCOMPAGNEMENT"), ("Haricots verts persillés", "ACCOMPAGNEMENT"),
    ("Carottes râpées", "ENTREE"), ("Potage minestrone", "ENTREE"), ("Pâté de campagne", "ENTREE"),
    # ambiguïtés qui ne doivent PAS être tranchées par le nom
    ("Pommes de terre sautées", "ACCOMPAGNEMENT"), ("Fruits de mer", None), ("Flan de légumes", None),
    ("Beignets de calamars", None), ("Croissant au jambon", None), ("Pâtes bolognaise", None),
    # têtes de dessert en version salée
    ("Crumble de légumes au chèvre", "PLAT"), ("Crumble de butternut", "PLAT"),
    ("Clafoutis salé aux poireaux et au camembert", "PLAT"), ("Tartelette forestière", "PLAT"),
    ("Cake jambon olives", "PLAT"), ("Tarte aux légumes", "PLAT"),
    ("Crumble aux pommes", "DESSERT"), ("Clafoutis aux cerises", "DESSERT"), ("Gâteau aux carottes", "DESSERT"),
    ("Muffin caramel beurre salé", "DESSERT"), ("Tarte tatin caramel au caramel salé", "DESSERT"),
    # la raclette est le plat, pas le fromage
    ("Raclette", "PLAT"),
    # l'article n'est retiré que suivi d'une espace ("Légumes" ne devient pas "gumes")
    ("Légumes vapeur", "ACCOMPAGNEMENT"), ("Lentilles", "ACCOMPAGNEMENT"), ("Les frites", "ACCOMPAGNEMENT"),
    ("Accompagnés de riz, grains et rougails", "ACCOMPAGNEMENT"), ("Tarte aux pêches", "DESSERT"),
    ("Brie aoc", "FROMAGE"), ("Pateis de natas", "DESSERT"), ("Crème de courge & pousses d'épinards", "ENTREE"),
    ("Tarte comtoise", "PLAT"),
])
def test_name_type(label, t):
    assert name_type(label) == t


def test_head():
    assert head("Sandwichs froids") == "sandwich"
    assert head("Ou 1 compote") == "compote"


def test_decide_conflict_goes_to_review():
    t, conf, src, review = decide(collections.Counter({"PLAT": 50}), "ENTREE", None, None)
    assert t == "ENTREE" and review


def test_decide_info_category():
    t, *_ = decide(collections.Counter({"INFO": 100}), None, None, None)
    assert t == "INFO"


@pytest.mark.parametrize("label, t", [
    ("Tortelini à la crème", "PLAT"), ("Pâtes sauce carbonara ou sauce volaille miel/moutarde", "PLAT"),
    ("Box tortellini bœuf sauce tomate", "PLAT"), ("Lasagnes", "PLAT"), ("Pâtes coudes", "ACCOMPAGNEMENT"),
    ("Féculents d'hiver", "ACCOMPAGNEMENT"), ("Légumes cuisinés", "ACCOMPAGNEMENT"),
    ("Poêlée de carottes miel et cumin", "ACCOMPAGNEMENT"), ("Écraser de pomme de terre", "ACCOMPAGNEMENT"),
    ("Riz aux champignons, poulet sauce aigre- douce", "PLAT"), ("Lentilles paysanne sans lardons", "ACCOMPAGNEMENT"),
    ("Poêlée de légumes tofu, sauce au curry japonais", "PLAT"), ("Blé thaï pané", "PLAT"),
    ("Baguette coleslaw", "PLAT"), ("Hamburger poulet/frites", "PLAT"), ("Edition limitée : le dark", "PLAT"),
    ("Canette rôtie sauce champignon", "PLAT"), ("Basse côte, frites supp", "PLAT"), ("Dalh coco", "PLAT"),
    ("Jambon blanc/jambon cru/assiette de maquereau", "ENTREE"), ("Duo nem et samoussa", "ENTREE"),
    ("Pâté forestier ou antigaspi", "ENTREE"), ("Houmous de carotte", "ENTREE"), ("Coleslaw aux fruits secs", "ENTREE"),
    ("Perle au saumon", "PLAT"), ("Frito mistro", "PLAT"), ("Crêpe jambon", "PLAT"),
    ("Tarte pomme amande/banane", "DESSERT"), ("Pain chocolat, croissant, chausson aux pommes", "DESSERT"),
    ("Panacotta chocolat", "DESSERT"), ("Nutella banane", "DESSERT"), ("Torsades, macatias, beignets", "DESSERT"),
    ("Chausson fromager tomate", "PLAT"), ("Jus végétal", "BOISSON"),
    # bûches, verrines, roulés : dessert seulement avec une garniture sucrée
    ("Bûche ganache chocolat", "DESSERT"), ("Buche poire-caramel beurre salé", "DESSERT"),
    ("Buchette praliné gianduja", "DESSERT"), ("Verrine d'agrumes au sirop de thé vert", "DESSERT"),
    ("Roulés crème de marron, framboise, chocolat", "DESSERT"), ("Sable noix de coco", "DESSERT"),
    ("Bonhomme de neige en meringue", "DESSERT"), ("Buche pure chèvre", None),
    ("Roulé de saumon au fromage frais", "ENTREE"), ("Verrine de surimi", "ENTREE"), ("Foie gras", "ENTREE"),
    ("Veggiflette des pommes de terre et fromage raclette", "PLAT"), ("Munstiflette aux champignons", "PLAT"),
    ("Tartifelette salade", "PLAT"), ("Cheeseburger", "PLAT"), ("Cannloni bolognaise", "PLAT"),
    ("Pintade sauce champignons et fruit rouge", "PLAT"), ("Merlus au basilic et au citron", "PLAT"),
    ("Duo de cabillaud et poulpe", "PLAT"), ("Hauts de cuisses de poulet farci au foie gras", "PLAT"),
    ("Mijoté de cerf aux châtaignes", "PLAT"), ("Noix d'encornet au curry", "PLAT"), ("Omeltte", "PLAT"),
    ("Carré de seitan provençale", "PLAT"), ("Gigolette de volaille, sauce aux champignons forestiers", "PLAT"),
    ("Crêpe aux champignos", "PLAT"), ("Crepe volaille", "PLAT"), ("Vol au vent", "PLAT"), ("Pinsa", "PLAT"),
    ("Tare flambée", "PLAT"), ("Kosbari", "PLAT"), ("Coucous du soleil", "PLAT"), ("Croûte forestière", "PLAT"),
    ("Jardin d'orient kebab", "PLAT"), ("Sce poulet kébab", None), ("Pâtes encornets", "PLAT"),
    ("Fondu de poireaux à la crème", "ACCOMPAGNEMENT"), ("Bouglour indienne, légumes verts", "ACCOMPAGNEMENT"),
    # pas des plats : informations, listes d'ingrédients
    ("Le pain est compris dans le repas", None), ("(lardons, crème, farine, ail, oignons, vin blanc)", None),
    ("Thon, échalotte, lait, farine, ail, crème, fumé de poisson", None), ("Pensez a vos couverts", None),
    ("Bonjour", None),
])
def test_hint_type(label, t):
    assert hint_type(label) == t


def test_decide_hint_is_last_resort():
    # l'indice ne passe qu'après les menus, et le plat reste à revoir
    t, _conf, src, review = decide(collections.Counter(), None, None, None, "PLAT")
    assert (t, src) == ("PLAT", "hint") and review
    t, *_ = decide(collections.Counter({"ENTREE": 5}), None, None, None, "PLAT")
    assert t == "ENTREE"
    t, *_ = decide(collections.Counter(), "DESSERT", None, None, "PLAT")
    assert t == "DESSERT"
