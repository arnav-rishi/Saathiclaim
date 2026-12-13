from app.nlu import registry
from app.nlu.validators import (
    chunk_generic, extract_vehicle, parse_vehicle, readback, segment_vehicle, valid_vehicle,
)


def test_standard_and_bh_series():
    assert valid_vehicle("KA05MX4321")
    assert valid_vehicle("DL3CAB1234")
    assert valid_vehicle("22BH4521AA")
    assert not valid_vehicle("ZZ05MX4321")  # bad state code
    assert segment_vehicle("KA05MX4321") == ["KA", "05", "MX", "4321"]
    assert segment_vehicle("22BH4521AA") == ["22", "BH", "4521", "AA"]


def test_slot_repair_letters_vs_digits():
    # STT heard O for 0 and S for 5 in the district slot
    p = parse_vehicle("KAOSMX4321")
    assert p.value == "KA05MX4321" and p.repairs == 2


def test_extract_from_noisy_stream():
    assert extract_vehicle("IKA05MX4321").value == "KA05MX4321"
    assert extract_vehicle("KAKA05MX4321").value == "KA05MX4321"


def test_readback_is_character_level():
    assert readback(segment_vehicle("KA05MX4321")) == "K A, zero five, M X, four three two one"


def test_policy_chunks_3_to_4():
    chunks = chunk_generic("MOT4829173")
    assert "".join(chunks) == "MOT4829173"
    assert all(1 <= len(c) <= 4 for c in chunks)


def test_registry_confusable_suggestion():
    # M/N confusion on a registry vehicle -> suggest the registry entry
    m = registry.best_match("KA05NX4321", "vehicle_number")
    assert m and m.value == "KA05MX4321" and not m.exact
    # exact hit
    assert registry.best_match("KA05MX4321", "vehicle_number").exact
    # far away -> no suggestion (never block on a miss)
    assert registry.best_match("UP32ZZ0001", "vehicle_number") is None
