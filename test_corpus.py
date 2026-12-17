from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import corpus

CLAUSE = ("This Order may be cited as the Example Order 2024, comes into force "
          "on 1st November 2024 and ceases to have effect on 1 February 2024.")


class PeriodTests(unittest.TestCase):
    def test_preserve_reversed_dates(self):
        self.assertEqual(corpus.period(CLAUSE.replace("force ", "force\n")),
                         (date(2024, 11, 1), date(2024, 2, 1)))

    def test_exclude_qualified_and_invalid_clauses(self):
        for text in ("Except for article 2, " + CLAUSE, CLAUSE + " Unless extended.",
                     CLAUSE.replace("1 February", "31 February")):
            self.assertIsNone(corpus.period(text))

    def test_stone_keeps_going_after_failure(self):
        first, last = corpus.period(CLAUSE)
        rows = [(0, "ssi/2024/1", first, last), (1, "ssi/2024/2", last, first)]
        with TemporaryDirectory() as tmp, patch.object(corpus, "DATA", Path(tmp)):
            self.assertEqual(corpus.check(rows), (10, 8, 2))
            self.assertEqual((Path(tmp) / "findings.csv").read_text().splitlines()[1:],
                             ["0,ssi/2024/1,2024-11-01,2024-02-01"])
