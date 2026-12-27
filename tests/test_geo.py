import math

import pytest

from fibernet.geo import Province, haversine_km, load_provinces_json


def main() -> None:
    provinces = load_provinces_json()
    assert len(provinces) == 34
    assert all(p.method == "trụ sở" for p in provinces)

    by_name = {p.name: p for p in provinces}
    assert "Hà Nội" in by_name and "TP. Hồ Chí Minh" in by_name

    # Khoảng cách bằng 0 với chính nó
    hn = by_name["Hà Nội"]
    assert haversine_km(hn, hn, 1.0) == 0.0

    # Kiểm tra tuyến tính theo hệ số địa hình k
    hcm = by_name["TP. Hồ Chí Minh"]
    d1 = haversine_km(hn, hcm, 1.0)
    d2 = haversine_km(hn, hcm, 1.5)
    assert abs(d2 - 1.5 * d1) < 1e-9

    # Đối xứng w(u, v) == w(v, u)
    assert abs(haversine_km(hn, hcm, 1.0) - haversine_km(hcm, hn, 1.0)) < 1e-12

    print(f"OK - Đã nạp {len(provinces)} tỉnh (trụ sở). Hà Nội -> TP.HCM: {d1:.2f} km")


def test_nan_coordinate_is_not_a_distance_of_zero() -> None:
    here = Province("A", "Điểm A", 21.0, 105.8, "thử")
    for lat, lon in ((math.nan, 105.8), (21.0, math.nan)):
        lost = Province("B", "Điểm B", lat, lon, "thử")
        assert math.isnan(haversine_km(here, lost)) and math.isnan(haversine_km(lost, here))


def test_nan_terrain_factor_is_rejected() -> None:
    here = Province("A", "Điểm A", 21.0, 105.8, "thử")
    with pytest.raises(ValueError, match="Hệ số địa hình"):
        haversine_km(here, here, math.nan)


if __name__ == "__main__":
    main()