from services.clipper import _hex_to_ass, _format_ts, POSITION_MAP, QUALITY_MAP


def test_hex_to_ass():
    assert _hex_to_ass("#FFFFFF") == "&H00FFFFFF"
    assert _hex_to_ass("#FF0000") == "&H000000FF"


def test_format_ts():
    assert _format_ts(0) == "00:00:00.000"
    assert _format_ts(65.5) == "00:01:05.500"
    assert _format_ts(3661.123) == "01:01:01.123"


def test_position_map():
    assert POSITION_MAP["top"] == 8
    assert POSITION_MAP["middle"] == 4
    assert POSITION_MAP["bottom"] == 2


def test_quality_map():
    assert QUALITY_MAP["720p"] == "1280x720"
    assert QUALITY_MAP["1080p"] == "1920x1080"
    assert QUALITY_MAP["4K"] == "3840x2160"
