import pytest
from services.analyzer import build_transcript_text, _find_best_segment


def test_build_transcript_text():
    segments = [
        {"start": 0.0, "end": 5.0, "text": "Hello world"},
        {"start": 5.0, "end": 10.0, "text": "This is a test"},
    ]
    result = build_transcript_text(segments)
    assert "[0.0 - 5.0] Hello world" in result
    assert "[5.0 - 10.0] This is a test" in result


def test_find_best_segment_empty():
    assert _find_best_segment([]) == []


def test_find_best_segment_single_short():
    segments = [{"start": 0.0, "end": 10.0, "text": "short"}]
    result = _find_best_segment(segments)
    assert len(result) == 1
    assert result[0]["start"] == 0.0
    assert result[0]["end"] == 10.0


def test_find_best_segment_with_max_sec():
    segments = [
        {"start": 0.0, "end": 5.0, "text": "hello world foo bar baz"},
        {"start": 5.0, "end": 10.0, "text": "short"},
        {"start": 10.0, "end": 100.0, "text": "a b c d e f g h i j k l m n o p"},
    ]
    result = _find_best_segment(segments, max_sec=10)
    assert len(result) == 1
    assert result[0]["end"] - result[0]["start"] <= 10
