import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from app.services.test_quote_cleanup import cleanup_quotes

class TestQuoteCleanupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"test.db"
        with closing(sqlite3.connect(self.path)) as c:
            c.executescript("""
                PRAGMA foreign_keys=ON;
                CREATE TABLE quote_requests(id INTEGER PRIMARY KEY, customer_name TEXT, company_name TEXT);
                CREATE TABLE commercial_quotes(id INTEGER PRIMARY KEY, enquiry_id INTEGER REFERENCES quote_requests(id), previous_id INTEGER REFERENCES commercial_quotes(id), status TEXT, archived_at TEXT, payload TEXT);
                CREATE TABLE commercial_quote_counter(id INTEGER PRIMARY KEY, last_id INTEGER);
                CREATE TABLE communications(id INTEGER PRIMARY KEY, quote_id INTEGER REFERENCES quote_requests(id));
                INSERT INTO quote_requests VALUES(1,'Customer TEST','Test company'),(2,'Real customer','Real company');
                INSERT INTO commercial_quote_counter VALUES(1,2);
                INSERT INTO communications VALUES(1,1);
            """)
            payload=json.dumps({"customer":{"name":"Customer TEST","company":"Test company"}})
            c.executemany("INSERT INTO commercial_quotes VALUES(?,?,?,?,?,?)",
                          [(1,1,None,"issued","date",payload),(3,1,1,"accepted","date",payload),(5,1,3,"draft","date",payload),
                           (6,1,None,"draft",None,payload),(7,2,None,"draft","date",payload)])
            c.commit()

    def count(self):
        with closing(sqlite3.connect(self.path)) as c:
            return c.execute("SELECT COUNT(*) FROM commercial_quotes").fetchone()[0]

    def test_preview_and_delete_entire_chain_preserving_number_and_enquiry(self):
        refs=["BCQ-000001","BCQ-000003","BCQ-000005"]
        preview=cleanup_quotes(self.path,refs)
        self.assertEqual(self.count(),5)
        cleanup_quotes(self.path,refs,apply=True,expected=preview)
        self.assertEqual(self.count(),2)
        with closing(sqlite3.connect(self.path)) as c:
            self.assertEqual(c.execute("SELECT last_id FROM commercial_quote_counter").fetchone()[0],7)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM quote_requests").fetchone()[0],2)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM communications").fetchone()[0],1)

    def test_refuse_incomplete_chain_active_unmarked_and_missing(self):
        for refs in (["BCQ-000001"],["BCQ-000005"],["BCQ-000006"],["BCQ-000007"],["BCQ-999999"],["all"]):
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                cleanup_quotes(self.path,refs)
        self.assertEqual(self.count(),5)

    def test_require_preview_and_rollback_on_missing_counter(self):
        refs=["BCQ-000001","BCQ-000003","BCQ-000005"]
        with self.assertRaises(ValueError):
            cleanup_quotes(self.path,refs,apply=True)
        preview=cleanup_quotes(self.path,refs)
        with closing(sqlite3.connect(self.path)) as c:
            c.execute("DELETE FROM commercial_quote_counter")
            c.commit()
        with self.assertRaises(ValueError):
            cleanup_quotes(self.path,refs,apply=True,expected=preview)
        self.assertEqual(self.count(),5)
