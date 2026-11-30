"""Offline tests with a payload captured from a real device (2026-11-30)."""
import json

from custom_components.aipai_ato.coordinator import parse_read_log

PAYLOAD = json.loads(
    '{"year":2026,"month":11,"day":30,"hour":1,"minute":43,"waterMode":1,"waterTime":30000,'
    '"isrun":1,"temp":"24.7","type":"readLog","msg":"{\\"m10\\":\\"38,45,33,0,35,35,20,12,13,42,24,45,40,37,48,34,36,57,26,10,30,16,2,26,31,51,41,70,19,57,56,\\",'
    '\\"m11\\":\\"34,28,41,40,31,28,37,50,38,48,58,21,2,12,34,46,6,0,45,46,36,39,54,32,32,34,25,11,7,13,0,\\"}"}'
)


async def test_parse_basic():
    d = parse_read_log(PAYLOAD)
    assert d["temperature"] == 24.7
    assert d["status"] == "running"
    assert d["fault"] is False
    assert d["water_mode"] == "timer"
    assert d["water_time"] == 30
    assert d["device_time"] == "2026-11-30 01:43"
    assert d["topups_today"] == 13
    assert d["topups_yesterday"] == 7
    assert d["topups_month"] == sum([34,28,41,40,31,28,37,50,38,48,58,21,2,12,34,46,6,0,45,46,36,39,54,32,32,34,25,11,7,13,0])


async def test_parse_offset_and_fault():
    p = dict(PAYLOAD, tempPlus=-0.5, isrun=2)
    d = parse_read_log(p)
    assert d["temperature"] == 24.2
    assert d["status"] == "fault"
    assert d["fault"] is True


async def test_month_boundary_yesterday():
    p = dict(PAYLOAD, day=1)
    d = parse_read_log(p)
    assert d["topups_today"] == 34
    assert d["topups_yesterday"] == 56  # Oct 31


async def test_parse_pumping():
    d = parse_read_log(dict(PAYLOAD, isrun=3))
    assert d["status"] == "pumping"
    assert d["pumping"] is True
