from docsorter.language_tests import detect


def test_ielts_report():
    r = detect("IELTS\nTest Report Form\nCandidate Number 123\nOverall Band Score\nBritish Council")
    assert r is not None and r.test == "IELTS"


def test_toefl_report():
    r = detect("TOEFL iBT\nTest Taker Score Report\nRegistration Number 0000\nTotal Score 95\nETS")
    assert r is not None and r.test == "TOEFL" and "95" in r.score


def test_pte_report():
    r = detect("PTE Academic\nScore Report Code ABC\nTest Taker ID 1\nCommunicative Skills\nOverall Score 65")
    assert r is not None and r.test == "PTE"


def test_topik_report():
    r = detect("TOPIK II\nNational Institute for International Education\nExaminee Number 1\nLevel 4")
    assert r is not None and r.test == "TOPIK" and r.score == "Level 4"


def test_cefr_certificate():
    r = detect("LanguageCert\nCommon European Framework\nThis is to certify\nLevel B2\nListening Reading Writing")
    assert r is not None and r.test == "CEFR"


def test_cv_quoting_a_score_is_not_a_test():
    assert detect("CURRICULUM VITAE\nIELTS Overall Band Score 6.5\nSkills: MS Office") is None
