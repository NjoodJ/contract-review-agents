from src.risk import assess, overall_level


def rules(cats):
    return {f.rule for f in assess(set(cats))}


def test_uncapped_liability_is_high():
    flags = assess({"Uncapped Liability", "Cap On Liability", "Governing Law"})
    assert overall_level(flags) == "HIGH"


def test_missing_cap_is_flagged():
    assert "no_liability_cap" in rules({"Governing Law"})


def test_uncapped_replaces_missing_cap_flag():
    assert "no_liability_cap" not in rules({"Uncapped Liability", "Governing Law"})


def test_auto_renewal_without_notice():
    assert "auto_renewal_no_exit" in rules({"Renewal Term", "Cap On Liability", "Governing Law"})
    assert "auto_renewal_no_exit" not in rules(
        {"Renewal Term", "Notice Period To Terminate Renewal", "Cap On Liability", "Governing Law"})


def test_clean_contract_has_no_flags():
    assert overall_level(assess({"Cap On Liability", "Governing Law"})) == "NONE"
