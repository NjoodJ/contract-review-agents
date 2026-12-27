from utils.risk_rules import assess_risk, overall_risk_level


def rules(categories):
    return {flag["rule"] for flag in assess_risk(categories)}


def test_uncapped_liability_is_high():
    flags = assess_risk({"Uncapped Liability", "Cap On Liability", "Governing Law"})
    assert overall_risk_level(flags) == "high"


def test_missing_cap_is_flagged():
    assert "no_liability_cap" in rules({"Governing Law"})


def test_uncapped_replaces_missing_cap_flag():
    assert "no_liability_cap" not in rules({"Uncapped Liability", "Governing Law"})


def test_auto_renewal_without_notice():
    assert "auto_renewal_no_exit" in rules({"Renewal Term", "Cap On Liability", "Governing Law"})
    assert "auto_renewal_no_exit" not in rules({
        "Renewal Term",
        "Notice Period To Terminate Renewal",
        "Cap On Liability",
        "Governing Law",
    })


def test_clean_contract_has_no_flags():
    assert overall_risk_level(assess_risk({"Cap On Liability", "Governing Law"})) == "none"
