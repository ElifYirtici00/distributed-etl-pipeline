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
        self.dept = self.folder / "dept.csv"
        self.dept.write_text(
            "deptno,dname,loc\n10,ACCOUNTS,NY\n20,RESEARCH,DALLAS\n"
            "30,SALES,CHICAGO\n40,OPERATIONS,BOSTON\n"
        )
        self.path = self.folder / "emp.csv"
        self.data = (
            "empno,ename,job,mgr,hiredate,sal,comm,deptno,img\n"
            "1,O'NEIL,CLERK,2,2-APR-1981,800,0,20,clerk.jpg\n"
            "2,LEE,MANAGER,,17-NOV-1980,5000,,20,lee.jpg\n"
        )
        self.data += "".join(
            f"{i},NAME{i},CLERK,1,2-APR-1981,900,,30,img{i}.jpg\n"
            for i in range(3, 15)
        )
        self.path.write_text(self.data)

    def test_truncated_employees(self):
        self.path.write_text(self.data.rsplit("\n", 2)[0] + "\n")
        with self.assertRaisesRegex(ValueError, "emp.csv: expected 14 rows, got 13"):
            load.batch(self.folder)

    def test_missing_unreferenced_department(self):
        self.dept.write_text(self.dept.read_text().split("40,OPERATIONS")[0])
        with self.assertRaisesRegex(ValueError, "dept.csv: expected 4 rows, got 3"):
            load.batch(self.folder)

    def test_extra_records(self):
        for path, extra in [(self.dept, "50,OTHER,LA\n"),
                            (self.path, "15,X,CLERK,1,2-APR-1981,900,,30,x.jpg\n")]:
            with self.subTest(path=path.name):
                data = path.read_text()
                path.write_text(data + extra)
                with self.assertRaisesRegex(ValueError, "expected .* rows"):
                    load.batch(self.folder)
                path.write_text(data)

    def test_mapping(self):
        dept, emp = load.batch(self.folder)
        self.assertEqual(list(dept), [10, 20, 30, 40])
        self.assertEqual(list(emp), [2, 1, *range(3, 15)])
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
        sql, params = cur.execute.call_args_list[len(tables[0]) + 2].args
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
        cur.execute.side_effect = [None] * (len(tables[0]) + 1) + [load.mysql.Error(errno=1062)]
        with self.assertRaisesRegex(RuntimeError, "insert emp ID=2: MySQL error 1062"):
            load.run({}, tables, False)
        db.rollback.assert_called_once()
        db.commit.assert_not_called()

    @patch("load.mysql.connect")
    def test_commit_failure_reports_uncertain_outcome(self, connect):
        tables = load.batch(self.folder)
        db = connect.return_value.__enter__.return_value
        cur = db.cursor.return_value.__enter__.return_value
        cur.fetchall.side_effect = [sorted(t.values()) for t in tables]
        db.commit.side_effect = load.mysql.Error(errno=2013)
        with self.assertRaisesRegex(RuntimeError, "commit .*uncertain.*--verify.*2013"):
            load.run({}, tables, False)
        db.commit.assert_called_once()
        db.rollback.assert_called_once()

    def test_verification_mismatch(self):
        tables = load.batch(self.folder)
        for verify in (False, True):
            with self.subTest(verify=verify), patch("load.mysql.connect") as connect:
                db = connect.return_value.__enter__.return_value
                cur = db.cursor.return_value.__enter__.return_value
                departments, employees = [sorted(t.values()) for t in tables]
                employees[0] = (1, "CHANGED", *employees[0][2:])
                cur.fetchall.side_effect = [departments, employees]
                with self.assertRaisesRegex(ValueError, "emp: database and CSV differ"):
                    load.run({}, tables, verify)
                db.commit.assert_not_called()
                db.rollback.assert_called_once()


if __name__ == "__main__":
    unittest.main()
