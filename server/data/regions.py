"""지역 데이터 (3단계부터 data/geo.py의 13주 군·국 전체를 쓴다)."""

from data.geo import REGIONS, travel_days  # noqa: F401


def region_label(rid):
    r = REGIONS[rid]
    return f"{r['province']} {r['name']}"
