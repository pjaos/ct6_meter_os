"""Tests for the peak day finder's time of day window and import/export choice."""

from datetime import date, datetime, timedelta

import pytest

from ct6 import ct6_data as cd
from ct6 import ct6_tariff as tf
from ct6.ct6_data import PeakEnergy

D1, D2, D3 = date(2026, 11, 2), date(2026, 11, 3), date(2026, 11, 4)


def day_slots(day, power, minutes=30):
    """@param power fn(hour as a float) -> (pos_kwh, neg_kwh) for a half-hour."""
    midnight = datetime.combine(day, datetime.min.time())
    rows = []
    for i in range(48):
        pos, neg = power(i / 2)
        rows.append({"slot": midnight + timedelta(minutes=30 * i), "pos_kwh": pos, "neg_kwh": -neg, "minutes": minutes})
    return rows


def night_and_day(night, daytime, export=0.0):
    return lambda h: (0.0, night) if h >= 23.5 or h < 5.5 else (export, daytime)


# D1: big cheap-rate charge. D2: most used in the day. D3: a sunny day with lots of export.
SLOTS = day_slots(D1, night_and_day(3.0, 0.2)) + day_slots(D2, night_and_day(0.1, 0.5)) + \
        day_slots(D3, night_and_day(0.1, 0.1, 1.0))


def find(frm, to, energy, slots=SLOTS, **kw):
    return cd.peak_window_kwh(slots, D1, D3, frm, to, energy, **kw)


def test_window_changes_the_peak_day():
    r = find("00:00", "00:00", PeakEnergy.IMPORT)
    assert r.peak_day == D1 and r.peak_kwh == pytest.approx(12 * 3 + 36 * 0.2)
    r = find("05:30", "23:30", PeakEnergy.IMPORT)
    assert r.peak_day == D2 and r.peak_kwh == pytest.approx(36 * 0.5)


def test_net_finds_the_export_day_and_its_sign():
    r = find("05:30", "23:30", PeakEnergy.NET)
    assert r.peak_day == D3 and r.peak_kwh == pytest.approx(-36 * 0.9)
    r = find("05:30", "23:30", PeakEnergy.EXPORT)
    assert r.peak_day == D3 and r.peak_kwh == pytest.approx(36)
    # A grid CT that reads import as positive
    r = find("05:30", "23:30", PeakEnergy.IMPORT, import_negative=False)
    assert r.peak_day == D3 and r.peak_kwh == pytest.approx(36)


def test_window_across_midnight_counts_for_the_day_it_starts():
    r = find("23:30", "05:30", PeakEnergy.IMPORT)
    # D1: 23:30 on D1 (3.0) + 00:00-05:30 on D2 (11 x 0.1). D3's window has no data after midnight.
    assert (r.peak_day, r.total_days, r.incomplete_days) == (D1, 3, 1)
    assert r.peak_kwh == pytest.approx(3.0 + 11 * 0.1)


def test_excluded_half_hours():
    ev = {datetime(2026, 11, 3, 8, 0) + timedelta(minutes=30 * i) for i in range(30)}
    assert find("05:30", "23:30", PeakEnergy.IMPORT, exclude=ev).peak_day == D1


def test_incomplete_days_only_matter_inside_the_window():
    missing = [s for s in SLOTS if s["slot"] != datetime(2026, 11, 3, 2, 0)]
    assert find("05:30", "23:30", PeakEnergy.IMPORT, missing).peak_day == D2
    missing = [s for s in SLOTS if s["slot"] != datetime(2026, 11, 3, 12, 0)]
    r = find("05:30", "23:30", PeakEnergy.IMPORT, missing)
    assert (r.peak_day, r.total_days, r.incomplete_days) == (D1, 3, 1)


def test_a_few_missing_minutes_are_filled():
    rows = day_slots(D1, lambda h: (0.0, 0.9), minutes=27)
    assert find("10:00", "12:00", PeakEnergy.IMPORT, rows).peak_kwh == pytest.approx(4.0)
    rows = day_slots(D1, lambda h: (0.0, 0.9), minutes=14)
    assert find("10:00", "12:00", PeakEnergy.IMPORT, rows).incomplete_days == 1


def test_window_times():
    assert cd.window_slots("23:30", "00:30") == [(0, 47), (1, 0)]
    assert len(cd.window_slots("00:00", "00:00")) == 48
    assert cd.window_datetimes(D1, D2, "23:30", "05:30") == (datetime(2026, 11, 2, 23, 30), datetime(2026, 11, 4, 5, 29, 59))
    assert cd.window_datetimes(D1, D1, "00:00", "00:00")[1] == datetime(2026, 11, 2, 23, 59, 59)
    for bad in ("05:15", "", None, "25:00"):
        with pytest.raises(ValueError):
            cd.window_slots(bad, "23:30")


def test_ev_rule_used_with_the_window():
    tariff = tf.Tariff(ev_slots_offpeak=True)
    ev = [{"slot": datetime(2026, 11, 3, 14, 0), "pos_kwh": 0.0, "neg_kwh": -3.5, "minutes": 30}]
    cheap, _ = tf.classify_ev_slots(ev, {datetime(2026, 11, 3, 14, 0): 3.8}, tariff)
    assert cheap == {datetime(2026, 11, 3, 14, 0)}


def test_text():
    r = find("05:30", "23:30", PeakEnergy.NET)
    text = cd.peak_window_text("Grid", D1, D3, "05:30", "23:30", PeakEnergy.NET, r)
    assert text == "Grid: Peak net export 05:30-23:30 = 32.40 kWh on 2026-11-04."
    r = find("00:00", "00:00", PeakEnergy.IMPORT)
    assert cd.peak_window_text("Grid", D1, D3, "00:00", "00:00", PeakEnergy.IMPORT, r, 1) == \
        "Grid: Peak import = 43.20 kWh on 2026-11-02. (1 cheap EV charging half-hour left out that day)"
    none = cd.PeakDayResult(D1, 0.0, 1, 0)
    assert "Try Export" in cd.peak_window_text("Solar", D1, D1, "05:30", "23:30", PeakEnergy.IMPORT, none)
    empty = cd.PeakDayResult(None, None, 0, 0)
    assert "for 05:30-23:30 found" in cd.peak_window_text("Solar", D1, D1, "05:30", "23:30", PeakEnergy.IMPORT, empty)


POWERS = [{"slot": datetime(2026, 11, 2, 2, 0), "min_w": -14000.0, "max_w": -300.0},   # Overnight charging
          {"slot": datetime(2026, 11, 3, 14, 0), "min_w": -7500.0, "max_w": -200.0},   # EV slot
          {"slot": datetime(2026, 11, 3, 18, 30), "min_w": -4200.0, "max_w": -900.0},
          {"slot": datetime(2026, 11, 4, 12, 0), "min_w": -100.0, "max_w": 5000.0}]    # Solar export


@pytest.mark.parametrize("frm,to,energy,kw,expected", [
    ("00:00", "00:00", PeakEnergy.NET, {}, POWERS[0]),
    ("23:30", "05:30", PeakEnergy.IMPORT, {}, None),        # Belongs to the night before the first day
    ("05:30", "23:30", PeakEnergy.IMPORT, {}, POWERS[1]),
    ("05:30", "23:30", PeakEnergy.IMPORT, {"exclude": {POWERS[1]["slot"]}}, POWERS[2]),
    ("05:30", "23:30", PeakEnergy.NET, {"exclude": {POWERS[1]["slot"]}}, POWERS[3]),
    ("05:30", "23:30", PeakEnergy.EXPORT, {}, POWERS[3]),
    ("05:30", "23:30", PeakEnergy.IMPORT, {"import_negative": False}, POWERS[3])])
def test_peak_power_half_hour(frm, to, energy, kw, expected):
    slot = cd.peak_window_power(POWERS, D1, D3, frm, to, energy, **kw)
    assert slot == (expected["slot"] if expected else None)


def test_peak_minute_and_text():
    rows = [{"TIMESTAMP": datetime(2026, 11, 3, 18, 30 + i), "W": w} for i, w in enumerate((-900.0, -4200.0, 300.0, None))]
    when, watts = cd.peak_minute(rows, "W", PeakEnergy.NET)
    assert (when.minute, watts) == (31, 4200.0)
    assert cd.peak_minute(rows, "W", PeakEnergy.EXPORT)[1] == 300.0
    text = cd.peak_power_text("Grid", D1, D3, "05:30", "23:30", PeakEnergy.IMPORT, when, watts, True)
    assert text == "Grid: Peak import 05:30-23:30 = 4.20 kW at 18:31 on 2026-11-03 (1 minute average). " \
                   "Cheap EV charging half-hours were left out."
    assert "No data" in cd.peak_power_text("Grid", D1, D3, "05:30", "23:30", PeakEnergy.NET, None, None)
