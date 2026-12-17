import csv
from pathlib import Path
import tempfile
import unittest

import duckdb

from corpus import STONE
import patterns


class PatternTests(unittest.TestCase):
    def setUp(self):
        self.db = duckdb.connect()
        self.addCleanup(self.db.close)
        self.db.execute("""create table legislation_section(legislation_id varchar, id varchar, text varchar);
            create table legislation(id varchar, enactment_date varchar, year integer, title varchar);
            create table amendment(changed_url varchar, changed_provision_url varchar,
            changed_provision varchar, affecting_url varchar,
            affecting_provision_url varchar, type_of_effect varchar)""")

    def add(self, text, number=1, act="A"):
        self.db.execute("insert into legislation_section values (?, ?, ?)",
                        [act, f"{act}/section/{number}", text])

    def test_text_patterns_and_scope(self):
        self.add('“cat” means “dog”. “dog” means “cat”. “rat” means “cat”.')
        self.add('“fee” has the meaning given by section 8 of this Act. '
                 'See section 1(2) of this Act and section 3 of the Other Act.', 2)
        self.add('The board must publish the report. The board must not publish the report.', 3)
        self.add('The board shall publish the report.', 8, 'B')
        self.add('“cat” means “rat”.', 9, 'B')
        self.db.execute("""insert into amendment values
            ('http://a','http://a/schedule/1','para. 1','http://x','http://x/1','substituted'),
            ('http://a','https://a/schedule/1','para. 1','http://x','http://x/2','omitted'),
            ('http://a','http://a/schedule/1','para. 2','http://x','http://x/3','omitted'),
            ('http://a','http://a/schedule/1','para. 1','http://y','http://y/1','revoked')""")
        cases = {name: hits for name, _, hits in patterns.textual(self.db)}
        self.assertEqual(len(cases["alias_cycle"]), 2)
        self.assertEqual([r[2] for r in cases["refs"]], ["A/section/8"])
        self.assertEqual([r[2] for r in cases["definitions"]], ["A/section/8"])
        self.assertEqual(len(cases["opposed_duties"]), 1)
        self.assertEqual(len(cases["competing_edits"]), 1)

    def test_numeric_checks(self):
        self.add('Aged 16 and under 20. Aged 19 but under 21. Aged 21 and under 25.')
        self.add('Aged 18 or over but under 18.', 2)
        self.add('Aged 16 and under 16½. Aged 16 and under 16 1/2. '
                 'Attained the age of 17 years but has not attained the age of 17 years 3 months.', 3)
        self.add('Not earlier than 5 days and not later than 2 days after registration. '
                 'Not earlier than 5 days and not later than 2 days before registration. '
                 'Not less than 3 days but not more than 3 days before registration.', 4)
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            stats = patterns.scan(self.db, folder, STONE)
            self.assertEqual(stats['age_bounds'], {'queries': 4, 'failed': 1})
            self.assertEqual(stats['age_overlap'], {'queries': 3, 'failed': 1})
            self.assertEqual(stats['deadline'], {'queries': 3, 'failed': 1})
            with (folder / 'numeric.csv').open() as f:
                failed = [row for row in csv.DictReader(f) if row['result'] == 'failed']
            self.assertEqual(len(failed), 3)

    def test_missing_index_and_reused_source_id(self):
        self.add('Article 7 of this Order. Aged 10 and under 15.')
        self.add('Aged 11 and under 16.')
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            stats = patterns.scan(self.db, folder, STONE)
            self.assertEqual(stats['refs'], {'extracted': 1, 'review': 0, 'unindexed': 1})
            self.assertEqual(stats['age_overlap']['queries'], 0)
            with (folder / "unindexed.csv").open() as f:
                self.assertEqual(next(csv.DictReader(f))["target"], "A/article/7")

    def test_commencement_precision_and_scope(self):
        self.db.execute("""insert into legislation(id,enactment_date,year) values
            ('A', '2024-03-01', 2024), ('B', null, 2024), ('C', null, null),
            ('D', '2024-02-01', 2024), ('D', '2024-03-01', 2024)""")
        self.add("1.—(1) This Order may be cited as the Sample Order 2024 and shall come into force on 29th February 2024.")
        self.add("This Order comes into force on 29 February 2024.", 2)
        self.add("This Order comes into force on 1 March 2024.", 3)
        self.add("These Rules come into operation on 1st January 2024.", act="B")
        self.add("These Rules come into force on 31 December 2023.", 2, "B")
        self.add("This Order comes into force on 31 February 2024.", 4)
        self.add("This Act shall be deemed to have come into force on 1 April 2023.", 5)
        self.add("This Order may be cited as the Earlier Order 2020 and comes into force on 1 May 2020.", 6)
        for act in ("C", "D"):
            self.add("This Act comes into force on 1 May 2023.", act=act)
        with tempfile.TemporaryDirectory() as tmp:
            stats = patterns.scan(self.db, Path(tmp), STONE)
            self.assertEqual(stats["commencement"], {"queries": 2, "failed": 1})
            self.assertEqual(stats["commencement_year"], {"queries": 2, "failed": 1})

    def test_amendment_quotes_follow_the_named_act(self):
        self.db.execute("""insert into legislation(id,title) values
            ('ukpga/1993/44','Crofters (Scotland) Act 1993'),
            ('other','Other Act 2000')""")
        self.add("Existing target", "50B", "ukpga/1993/44")
        self.add("Indexed", 1, "other")
        self.add('Section 1) **Crofters (Scotland) Act 1993**\n'
                 '1) The Crofters (Scotland) Act 1993 is modified as follows.\n'
                 'For “section 50B of this Act” substitute “section 50B(6) of this Act”.\n'
                 'Section 2) **Other Act 2000**\nFor “section 50B of this Act” substitute “x”.\n'
                 'Also see section 4 of this Act.', act="asp/2026/17")
        self.add('For “section 50B of this Act” substitute “x”.', 2, 'asp/2026/17')
        hits = list(patterns.references(self.db))[0][2]
        self.assertEqual({row[2] for row in hits}, {"other/section/50B", "asp/2026/17/section/4", None})
        self.assertEqual(self.db.execute("""select count(*) from refs_checked
            where target='ukpga/1993/44/section/50B' and not missing""").fetchone()[0], 2)

    def test_periods_and_older_commencement_forms(self):
        self.db.execute("insert into legislation values ('A', '2022-02-01', 2022, 'Test')")
        self.add('(2) These Rules shall come into operation on the 1st day of January, 2022.')
        self.add('This Regulation shall enter into force on 4 February 2022.', 2)
        self.add('The period from 1 May 2022 to 30 April 2022.', 3)
        self.add('The period beginning on 2 July 2022 and ending on 2 July 2022.', 4)
        self.add('Change the date from 1 May 2022 to 30 April 2022.', 5)
        with tempfile.TemporaryDirectory() as tmp:
            stats = patterns.scan(self.db, Path(tmp), STONE)
            for key in ("commencement", "date_range"):
                self.assertEqual(stats[key], {"queries": 2, "failed": 1})

    def test_commencement_context_before_date_comparison(self):
        self.db.execute("""insert into legislation values
            ('eudn/2007/477', '2007-06-25', 2007, 'Commission Decision of 25 June 2007'),
            ('A', '2024-02-01', 2024, 'The Sample (Amendment) Order 2024')""")
        self.db.executemany("insert into legislation_section values (?, ?, ?)", [
            ('eudn/2007/477', 'eudn/2007/477/annex',
             'ANNEX Federal Act on television rights\n§ 11\nThis Act shall enter into force on 1 August 2001.'),
            ('eudn/2007/477', 'eudn/2007/477/annex/2',
             'ANNEX Proposal for\nDECISION No …\nThis Decision shall enter into force on 1 January 2011.'),
            ('A', 'A/article/2', 'For article 1 substitute—\nThis Order comes into force on 1 June 2024.'),
            ('A', 'A/article/3', 'These Regulations shall come into force on 1 April 2024.'),
            ('A', 'A/annex/1', 'This Order comes into force on 1 May 2024.'),
            ('A', 'A/annex/2', 'This Order may be cited as the Sample (Amendment) Order 2024 and comes into force on 1 June 2024.'),
            ('A', 'A/article/1', 'This Order may be cited as the Unrelated Traffic Order 2024 and comes into force on 1 March 2024.'),
        ])
        with tempfile.TemporaryDirectory() as tmp:
            stats = patterns.scan(self.db, Path(tmp), STONE)
            self.assertEqual(stats["commencement"], {"queries": 1, "failed": 0})
            with (Path(tmp) / "contexts.csv").open() as f:
                contexts = {r["source"]: r["context"] for r in csv.DictReader(f)}
            self.assertEqual(contexts, {
                'eudn/2007/477/annex': 'embedded_legislation',
                'eudn/2007/477/annex/2': 'embedded_legislation',
                'A/article/2': 'amendment', 'A/article/3': 'unknown_context',
                'A/annex/1': 'unknown_context', 'A/annex/2': 'parent_legislation',
                'A/article/1': 'unknown_context',
            })

    def test_citation_identity(self):
        text = ('This Order may be cited as the Police Act 1988 (Amendment) '
                '(No. 2) Order 2024 and comes into force on 1 January 2024.')
        match = patterns.COMMENCEMENT.search(text)
        for number, suffix, expected in [
            (2, '2024', 'parent_legislation'),
            (2, '2', 'parent_legislation'),
            (3, '2024', 'unknown_context'),
            (2, '2023', 'unknown_context'),
        ]:
            title = f'The Police Act 1988 (Amendment) (No. {number}) Order {suffix}'
            with self.subTest(title=title):
                context, _ = patterns.classify('A', 'A/article/1', text, match, title, 2024)
                self.assertEqual(context, expected)

    def test_replacement_heading_is_not_parent_text(self):
        self.add('Aged 18 and under 25.\n'
                 '“cat” means “dog”.\nThe board must publish the report.\n'
                 'For regulation 75 there shall be substituted the following—\n'
                 'Section 75) **Interpretation**\n'
                 'Aged 18 and under 26. Aged 30 and under 25.\n'
                 '“dog” means “cat”.\nThe board must not publish the report.\n'
                 'Not earlier than 5 days and not later than 2 days after registration.\n'
                 'Period from 1 June 2024 to 1 May 2024.\n'
                 'This Order comes into force on 1 June 2023.\n'
                 '“fee” has the meaning given by section 99 of this Act.\n'
                 'Section 9) **Further provisions**\n'
                 'Aged 30 and under 35. See section 10 of this Act.')
        self.db.execute("insert into legislation values ('A', '2024-01-01', 2024, 'Test Order 2024')")
        with tempfile.TemporaryDirectory() as tmp:
            stats = patterns.scan(self.db, Path(tmp), STONE)
            self.assertEqual(stats["age_bounds"], {"queries": 2, "failed": 0})
            self.assertEqual(stats["age_overlap"], {"queries": 1, "failed": 0})
            for key in ("deadline", "date_range", "commencement"):
                self.assertEqual(stats[key]["queries"], 0)
            for key in ("alias_cycle", "opposed_duties"):
                self.assertEqual(stats[key], {"extracted": 1, "review": 0})
            self.assertEqual(stats["refs"], {"extracted": 2, "review": 1, "unindexed": 1})
            self.assertEqual(stats["definitions"]["unindexed"], 1)
            with (Path(tmp) / "contexts.csv").open() as f:
                rows = list(csv.DictReader(f))
            replacement = {r["pattern"] for r in rows if r["context"] == "amendment"}
            self.assertTrue({"age_bounds", "date_range", "deadline", "alias_cycle",
                             "opposed_duties", "commencement"} <= replacement)

    def test_embedded_and_quoted_matches_do_not_suppress_parent(self):
        self.add('“Aged 18 and under 21.” Aged 18 and under 21.\n'
                 'DRAFT DECISION\nAged 19 and under 22. See section 5 of this Act.')
        self.add('See article 7 of this Order.', act='ukpga/2000/1')
        with tempfile.TemporaryDirectory() as tmp:
            stats = patterns.scan(self.db, Path(tmp), STONE)
            self.assertEqual(stats["age_bounds"]["queries"], 1)
            self.assertEqual(stats["age_overlap"]["queries"], 0)
            self.assertEqual(stats["refs"]["unindexed"], 2)
            with (Path(tmp) / "contexts.csv").open() as f:
                self.assertEqual({row["context"] for row in csv.DictReader(f)},
                                 {"parent_legislation", "embedded_legislation", "unknown_context"})

    def test_edit_provisions_must_belong_to_both_instruments(self):
        self.db.execute("""insert into amendment values
            ('http://a','http://a/1','s. 1','http://x','http://x/1','substituted'),
            ('http://a','http://a/1','s. 1','http://x','http://xx/2','omitted'),
            ('http://b','http://a/1','s. 1','http://x','http://x/3','revoked')""")
        with tempfile.TemporaryDirectory() as tmp:
            stats = patterns.scan(self.db, Path(tmp), STONE)
            self.assertEqual(stats["competing_edits"], {"extracted": 1, "review": 0})
            with (Path(tmp) / "contexts.csv").open() as f:
                self.assertEqual(sorted(r["owner"] for r in csv.DictReader(f)), ["", "", "https://a"])

    def test_speed_limit_spacing_in_order_titles(self):
        self.assertEqual(patterns.title_words("The Road (40mph) Order 2011"),
                         patterns.title_words("Road (40 mph) Order 2011"))
