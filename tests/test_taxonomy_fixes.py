from canopy import taxonomy
from canopy.loaders import call_type_tokens


def test_current_bird_names():
    for old, new in taxonomy.CURRENT_NAMES.items():
        assert taxonomy.postfix({"label": old, "rank": "SPECIES"})["label"] == new
        assert taxonomy.postfix({"label": new})["label"] == new


def test_lizard_is_order_in_reptilia():
    out = taxonomy.postfix({"label": "Squamata", "rank": "CLASS", "class": "Squamata"})
    assert (out["rank"], out["class"]) == ("ORDER", "Reptilia")


def test_aliases():
    assert taxonomy.ALIASES["badger"] == "Taxidea taxus"
    assert taxonomy.ALIASES["opossum"] == "Didelphis virginiana"
    assert taxonomy.postfix({}) == {}


def test_call_type_parsing():
    assert call_type_tokens("male call") == {"call"}
    assert call_type_tokens("+ call juvenile") == {"call"}
    assert call_type_tokens("flight call") == set()
    assert call_type_tokens("song") == set()
