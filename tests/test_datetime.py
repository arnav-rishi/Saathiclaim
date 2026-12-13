from datetime import datetime

import pytest

from app.nlu import datetime_resolver as dt

NOW = datetime(2026, 12, 13, 15, 0, tzinfo=dt.IST)


@pytest.mark.parametrize("utt,expected", [
    ("kal raat 9:40 baje", "2026-12-12T21:40"),
    ("aaj subah 9 baje", "2026-12-13T09:00"),
    ("around 9:40", "2026-12-13T09:40"),          # 9:40 PM today is in the future -> AM
    ("nine forty pm yesterday", "2026-12-12T21:40"),
    ("parso shaam saade saat baje", "2026-12-11T19:30"),
    ("2 ghante pehle", "2026-12-13T13:00"),
    ("कल रात 10 बजे", "2026-12-12T22:00"),
    ("yesterday 14:30", "2026-12-12T14:30"),
])
def test_resolves(utt, expected):
    r = dt.parse(utt, NOW, "hi")
    assert r.complete, r
    assert r.value.strftime("%Y-%m-%dT%H:%M") == expected


def test_ambiguous_hour_asks_am_pm():
    r = dt.parse("kal 9 baje", NOW, "hi")
    assert r.needs_ampm and not r.complete
    r2 = dt.apply_ampm(r, "raat", NOW)
    assert r2.value.strftime("%Y-%m-%dT%H:%M") == "2026-12-12T21:00"
    r3 = dt.apply_ampm(dt.parse("kal 9 baje", NOW, "hi"), "PM", NOW)
    assert r3.value.hour == 21


def test_day_without_time_needs_time():
    r = dt.parse("aaj", NOW, "hi")
    assert r.needs_time and r.day_offset == 0
