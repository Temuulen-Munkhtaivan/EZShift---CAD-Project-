from scheduling import shifts_overlap


def test_overlapping_shifts():
    result = shifts_overlap(
        "09:00", "17:00",
        "12:00", "15:00"
    )

    assert result is True


def test_non_overlapping_shifts():
    result = shifts_overlap(
        "09:00", "12:00",
        "12:00", "16:00"
    )

    assert result is False
