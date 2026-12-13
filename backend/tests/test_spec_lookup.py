"""规格查找的变体和判定。不连接数据库。"""
import pytest

from app.spec_lookup import (
    DELETE,
    EXACT,
    NOT_FOUND,
    PENDING,
    RENAME,
    SERIES,
    classify_match,
    confirm_delete,
    compact,
    generate_variants,
    model_in_text,
    naming_equivalent,
    prefix_only_difference,
    same_exact,
    search_queries,
)


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    yield


def test_arista_hyphen_and_order_code_variants():
    variants = generate_variants("阿里斯塔/Arista", "7512-R3", "7500R3")
    folded = {item.casefold() for item in variants}
    assert "7512-r3" in folded
    assert "7512r3" in folded
    assert "dcs-7512r3" in folded
    assert any(item.casefold().startswith("7500r3") for item in variants)


def test_exact_keeps_hyphen_rename_drops_it():
    assert same_exact("7512R3", "7512r3")
    assert not same_exact("7512-R3", "7512R3")
    assert compact("7512-R3") == compact("DCS-7512R3".removeprefix("DCS-"))
    assert prefix_only_difference("7512R3", "DCS-7512R3")


def test_classify_exact_rename_series_and_reject():
    assert classify_match(
        "7512R3", "7512R3", in_series_table=True, per_model_column=True, same_product=True, found_page=True,
    ) == EXACT
    assert classify_match(
        "7512-R3", "DCS-7512R3", in_series_table=True, per_model_column=True, same_product=True, found_page=True,
    ) == RENAME
    assert classify_match(
        "7512R3", "7512R3", in_series_table=True, per_model_column=False, same_product=True, found_page=True,
    ) == SERIES
    # 槽位数不同，不能当成写法偏差
    assert classify_match(
        "7512R3", "7516R3", in_series_table=False, per_model_column=False, same_product=True, found_page=True,
    ) == PENDING
    assert classify_match(
        "DL883", None, in_series_table=False, per_model_column=False, same_product=False, found_page=False,
    ) == NOT_FOUND


def test_delete_is_a_documented_label_not_inferred_from_silence():
    assert DELETE == "删除候选"
    assert confirm_delete("命名不符") == DELETE
    assert confirm_delete("官方清单无此型号") == DELETE
    assert confirm_delete("拼接错误") == DELETE
    assert confirm_delete("") == NOT_FOUND
    assert confirm_delete("检索没找到") == NOT_FOUND
    assert confirm_delete("停产下架") == NOT_FOUND
    assert confirm_delete("官网404") == NOT_FOUND


def test_queries_include_vendor_site():
    queries = search_queries("华为/HUAWEI", "S5735-L24T4S-A1", "S5735")
    assert any("site:support.huawei.com" in item or "site:e.huawei.com" in item for item in queries)
    assert any("S5735" in item for item in queries)


def test_model_must_appear_in_datasheet_text():
    text = "7800R3 is another chassis. The 7500R3 table lists 7512R and DCS-7512R3."
    assert model_in_text(text, "7512-R3", "DCS-7512R3")
    assert not model_in_text(text, "7516R3")


def test_generation_spellings_match_and_different_generations_do_not():
    assert naming_equivalent("DL380 Gen6", "DL380 G6")
    assert naming_equivalent("DL380 Generation 8", "DL380 G8")
    assert naming_equivalent("ProLiant DL380 Gen8", "DL380 G8")
    assert naming_equivalent("S5700 V2", "S5700 版本2")
    assert naming_equivalent("S5700-V2", "S5700 Ver.2")
    assert naming_equivalent("７５１２-Ｒ３", "7512R3")
    assert naming_equivalent("S5720-32X-EI", "S5720-32X-EI-AC")
    assert naming_equivalent("S5720-32X-EI-BND", "LS-S5720-32X-EI")
    assert naming_equivalent("SecPath F1000-AK1150", "F1000-AK1150")
    assert naming_equivalent("S510048PEI(DC)", "S5100-48P-EI")
    assert not naming_equivalent("DL380 Gen6", "DL380 Gen8")
    assert not naming_equivalent("DL380 Gen8", "DL380p Gen8")
    assert not naming_equivalent("DL380 Gen8", "DL380e Gen8")
    assert not naming_equivalent("S5700 V2", "S5700 V5")
    assert not naming_equivalent("7512R3", "7516R3")


def test_ambiguous_gen8_does_not_rename_to_p_or_e():
    assert classify_match(
        "DL380 Gen8", "DL380 G8", in_series_table=False, per_model_column=True, same_product=True, found_page=True,
    ) == RENAME
    assert classify_match(
        "DL380 Gen8", "DL380p Gen8", in_series_table=True, per_model_column=True, same_product=True, found_page=True,
    ) == PENDING


def test_generation_spelling_counts_as_seen_in_text():
    assert model_in_text("HPE ProLiant DL380 G6 quickspecs", "DL380 Gen6")
    assert not model_in_text("HPE ProLiant DL380p Gen8 quickspecs", "DL380 Gen8")
