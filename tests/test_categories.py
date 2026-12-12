from docsorter.categories import CHECK_FILE, Category, CheckReason, file_stem, from_label


def test_fixed_numbers_and_stems():
    assert file_stem(Category.FATHER_NID) == "6 FATHER NID"
    assert file_stem(Category.ID_CARD_CV) == "15 ID CARD-CV"
    assert file_stem(Category.STATEMENT_STUDY_PLAN) == "17 PERSONAL STATEMENT-STUDY PLAN"
    assert file_stem(Category.OTHERS) == "20 OTHERS"
    assert len(Category) == 20 and from_label("Trade Licence") is Category.TRADE_LICENCE


def test_check_file_names():
    assert CHECK_FILE[CheckReason.NOT_SORTED] == "CHECK - NOT SORTED"
    assert CHECK_FILE[CheckReason.OWNER_UNKNOWN] == "CHECK - NID OWNER UNKNOWN"
