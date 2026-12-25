"""Convert marker IDs without sending out-of-range values to a database."""


def marker_number(value: str) -> int:
    if not value.isascii() or not value.isdecimal() or len(value) > 19:
        return 0
    number = int(value)
    return number if number <= 9223372036854775807 else 0
