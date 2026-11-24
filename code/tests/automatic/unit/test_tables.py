# Copyright © 2026 Alexis Ioachim. Project: PO Partner, AI assistant for Product Owners. All rights reserved.
"""Conventions of the schema: table names, enumeration values, timezone-aware timestamps."""

import re
from enum import StrEnum

from sqlalchemy import DateTime
from sqlmodel import SQLModel

from backend.domain import enumerations

IDENTIFIER = re.compile(r"[a-z]+(_[a-z]+)*")
SINGULAR_EXCEPTIONS = {"settings"}  # the configuration store, owner's decision (M2)


def test_table_names_are_singular_snake_case():
    names = set(SQLModel.metadata.tables)
    assert len(names) == 12  # M17: story; M22: conversation
    for name in names:
        assert IDENTIFIER.fullmatch(name), name
        assert name in SINGULAR_EXCEPTIONS or not name.endswith("s"), name


def test_enumeration_values_are_lowercase_identifiers():
    enums = [
        obj
        for obj in vars(enumerations).values()
        if isinstance(obj, type) and issubclass(obj, StrEnum) and obj is not StrEnum
    ]
    assert len(enums) >= 6
    for enum in enums:
        for member in enum:
            assert IDENTIFIER.fullmatch(member.value), member


def test_every_timestamp_column_is_timezone_aware():
    for table in SQLModel.metadata.tables.values():
        for column in table.columns:
            if isinstance(column.type, DateTime):
                assert column.type.timezone, f"{table.name}.{column.name} is a naive timestamp"
