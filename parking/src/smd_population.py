"""Read the Office of Planning's published 2020 population by 2023 SMD."""

import re


def read_population(path, expected_ids):
    import openpyxl

    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheet = workbook["Sheet1"]
    result = {}
    cells = {}
    for row in sheet.iter_rows():
        key = row[0].value
        if not isinstance(key, str) or not re.fullmatch(
            r"[1-8](?:/[1-8])?[A-Z]\d{2}", key.strip()
        ):
            continue
        key = key.strip()
        value = row[1].value
        if key in result:
            raise ValueError("Duplicate published SMD population " + key)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or int(value) != value
            or value < 0
        ):
            raise ValueError("Invalid published population " + key)
        result[key] = int(value)
        cells[key] = "Sheet1!" + row[1].coordinate
    workbook.close()
    if set(result) != set(expected_ids):
        raise ValueError("Published SMD population IDs differ from boundaries")
    if sum(result.values()) != 689545:
        raise ValueError("Published SMD population does not reconcile to Census total")
    return result, cells
