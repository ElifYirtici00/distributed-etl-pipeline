import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "mysql"))
import load


class MySQLTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        (self.folder / "dept.csv").write_text("deptno,dname,loc\n20,RESEARCH,DALLAS\n")
        self.path = self.folder / "emp.csv"
        self.data = (
            "empno,ename,job,mgr,hiredate,sal,comm,deptno,img\n"
            "1,O'NEIL,CLERK,2,2-APR-1981,800,0,20,clerk.jpg\n"
            "2,LEE,MANAGER,,17-NOV-1980,5000,,20,lee.jpg\n"
        )
        self.path.write_text(self.data)

    def test_mapping(self):
        dept, emp = load.batch(self.folder)
        self.assertEqual(list(dept), [20])
        self.assertEqual(list(emp), [2, 1])
        self.assertIsNone(emp[2][3])
        self.assertIsNone(emp[2][6])
        self.assertEqual(emp[1][6], 0)
        self.assertEqual(str(emp[1][4]), "1981-04-02")

    def test_invalid_rows(self):
        for old, new in [("1,O", "2,O"), ("800,", "800.123,"),
                         ("20,clerk", "99,clerk"), ("2-APR", "32-APR"),
                         ("CLERK,2", "CLERK,1"), ("CLERK,2", "CLERK,3")]:
            with self.subTest(new=new):
                self.path.write_text(self.data.replace(old, new, 1))
                with self.assertRaises(ValueError):
                    load.batch(self.folder)

    def test_invalid_config(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaisesRegex(ValueError, "MYSQL_HOST"):
                load.settings()
            os.environ.update(MYSQL_HOST="127.0.0.1", MYSQL_PORT="0",
                              MYSQL_DATABASE="test", MYSQL_USER="test",
                              MYSQL_PASSWORD="dummy")
            with self.assertRaisesRegex(ValueError, "MYSQL_PORT"):
                load.settings()

    @patch("load.mysql.connect")
    def test_unavailable(self, connect):
        connect.side_effect = load.mysql.Error(errno=2003)
        with self.assertRaisesRegex(RuntimeError, "connect: MySQL error 2003"):
            load.run({}, load.batch(self.folder), False)

    @patch("load.mysql.connect")
    def test_write_and_verify(self, connect):
        tables = load.batch(self.folder)
        db = connect.return_value.__enter__.return_value
        cur = db.cursor.return_value.__enter__.return_value
        cur.fetchall.side_effect = [sorted(t.values()) for t in tables] * 2
        load.run({}, tables, False)
        sql, params = cur.execute.call_args_list[3].args
        self.assertNotIn("O'NEIL", sql)
        self.assertEqual(sql.count("%s"), 9)
        self.assertEqual(params, tables[1][1])
        db.commit.assert_called_once()
        cur.execute.reset_mock()
        load.run({}, tables, True)
        self.assertEqual(cur.execute.call_count, 2)
        for call in cur.execute.call_args_list:
            self.assertTrue(call.args[0].startswith("SELECT "))

    @patch("load.mysql.connect")
    def test_rollback_on_duplicate_after_department(self, connect):
        tables = load.batch(self.folder)
        db = connect.return_value.__enter__.return_value
        cur = db.cursor.return_value.__enter__.return_value
        cur.fetchall.return_value = list(tables[0].values())
        cur.execute.side_effect = [None, None, load.mysql.Error(errno=1062)]
        with self.assertRaisesRegex(RuntimeError, "insert emp ID=2: MySQL error 1062"):
            load.run({}, tables, False)
        db.rollback.assert_called_once()
        db.commit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
