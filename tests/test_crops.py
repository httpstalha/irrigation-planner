import pytest

from fasalpaani.crops import (
    CROPS,
    SOILS,
    crop_coefficient,
    get_crop,
    get_soil,
    growth_stage,
    readily_available_water_mm,
    stress_coefficient,
    total_available_water_mm,
)


@pytest.mark.parametrize("name", sorted(CROPS))
def test_every_crop_kc_curve_bounded(name):
    crop = get_crop(name)
    for das in range(0, crop.total_days + 30, 7):
        assert 0.1 <= crop_coefficient(crop, das) <= 1.4


@pytest.mark.parametrize("name", sorted(CROPS))
def test_kc_reaches_mid_season_peak(name):
    crop = get_crop(name)
    ini, dev, mid, _ = crop.stage_days
    assert crop_coefficient(crop, ini + dev + mid // 2) == pytest.approx(crop.kc_mid)


def test_kc_interpolates_during_development():
    wheat = get_crop("wheat")
    ini, dev, _, _ = wheat.stage_days
    mid_dev = crop_coefficient(wheat, ini + dev // 2)
    assert wheat.kc_ini < mid_dev < wheat.kc_mid


def test_kc_after_season_is_end_value():
    wheat = get_crop("wheat")
    assert crop_coefficient(wheat, wheat.total_days + 50) == wheat.kc_end


def test_growth_stages_progress():
    wheat = get_crop("wheat")
    assert growth_stage(wheat, 0) == "initial"
    assert growth_stage(wheat, wheat.total_days + 1) == "mature"


def test_unknown_crop_and_soil_raise():
    with pytest.raises(ValueError):
        get_crop("quinoa")
    with pytest.raises(ValueError):
        get_soil("peat")


def test_soil_name_normalisation():
    assert get_soil("Clay Loam").name == "clay_loam"
    assert get_soil("sandy-loam").name == "sandy_loam"


@pytest.mark.parametrize("soil_name", sorted(SOILS))
def test_taw_and_raw_relationship(soil_name):
    wheat, soil = get_crop("wheat"), get_soil(soil_name)
    taw, raw = total_available_water_mm(wheat, soil), readily_available_water_mm(wheat, soil)
    assert taw > raw > 0
    assert raw == pytest.approx(taw * wheat.depletion_fraction)


def test_clay_holds_more_water_than_sand():
    wheat = get_crop("wheat")
    assert total_available_water_mm(wheat, get_soil("clay")) > total_available_water_mm(wheat, get_soil("sand"))


def test_stress_coefficient_bounds():
    wheat, loam = get_crop("wheat"), get_soil("loam")
    taw, raw = total_available_water_mm(wheat, loam), readily_available_water_mm(wheat, loam)
    assert stress_coefficient(0, wheat, loam) == 1.0
    assert stress_coefficient(raw, wheat, loam) == 1.0
    assert stress_coefficient(taw, wheat, loam) == 0.0
    assert 0 < stress_coefficient((raw + taw) / 2, wheat, loam) < 1
