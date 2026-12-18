from agent import issue_classifier as ic


def test_ticket_id_parsing_variants():
    for s in ["CF-1004", "cf 1004", "C F 1 0 0 4", "C.F. 1004", "status of cf1004 please"]:
        assert ic.find_ticket_id(s) == "CF-1004", s
    assert ic.find_ticket_id("room 204 block A") is None


def test_urgency_rules():
    assert ic.classify_urgency("sparks coming from the socket") == "Critical"
    assert ic.classify_urgency("no water in our block") == "High"
    assert ic.classify_urgency("fan not working") == "Medium"
    assert ic.classify_urgency("minor paint peeling") == "Low"


def test_rule_based_tenglish():
    out = ic.normalize_extraction(ic.rule_based_extract("Room lo fan work avvatledu"))
    assert out["category"] == "Electrical"
    assert out["language"] == "mixed"
    assert out["issue_clear"] is True


def test_rule_based_vague_is_unclear():
    for text in ["Water problem in hostel", "Something is wrong with electricity"]:
        out = ic.normalize_extraction(ic.rule_based_extract(text))
        assert out["issue_clear"] is False, text


def test_block_and_room_extraction():
    assert ic.extract_block("it's in block B") == "B"
    assert ic.extract_block("A block, room 204") == "A"
    assert ic.extract_block("water problem in hostel") is None
    assert ic.extract_room("block B room number 204") == "204"
    assert ic.extract_room("204", bare_ok=True) == "204"
    assert ic.extract_room("204") is None


def test_normalize_extraction_rejects_garbage():
    out = ic.normalize_extraction({"intent": "hack", "category": "Nonsense", "block": "null", "urgency": "ASAP"})
    assert out["intent"] == "other" and out["category"] is None and out["block"] is None and out["urgency"] is None
    assert ic.normalize_extraction("not a dict")["intent"] == "other"
