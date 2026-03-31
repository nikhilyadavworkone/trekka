"""Thin Neo4j driver wrapper; session lifecycle per request or call site."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Generator

from neo4j import Driver, GraphDatabase

from trekka import constants

_driver: Driver | None = None


def get_driver() -> Driver:
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(
            constants.NEO4J_URI,
            auth=(constants.NEO4J_USER, constants.NEO4J_PASSWORD),
        )
    return _driver


@contextmanager
def session() -> Generator:
    drv = get_driver()
    with drv.session() as sess:
        yield sess


def close_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None
