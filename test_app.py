import os, sqlite3, tempfile, unittest
from app import create_app
from calc import stats


class Calc(unittest.TestCase):
    def test_against_brute_force(self):
        for target in range(1, 101):
            for total in range(1, 41):
                for a in range(total + 1):
                    s = stats(a, total, target)
                    meets = lambda x, n: x * 100 >= target * n
                    if meets(a, total):
                        k = s["safe"]
                        self.assertTrue(meets(a, total + k) and not meets(a, total + k + 1))
                    elif target < 100:
                        k = s["need"]
                        self.assertTrue(meets(a + k, total + k) and not meets(a + k - 1, total + k - 1))
                    else:
                        self.assertIsNone(s["need"])

    def test_empty(self):
        self.assertIsNone(stats(0, 0, 75)["percent"])


class Web(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), "t.db")
        self.c = create_app(self.path).test_client()
        self.t = self.token()
        self.post("/signup", username="asha", password="password1")
        self.t = self.token()

    def token(self):
        self.c.get("/login")
        with self.c.session_transaction() as s:
            return s["token"]

    def post(self, url, **data):
        return self.c.post(url, data=dict(data, token=self.t), follow_redirects=True)

    def test_new_features(self):
        self.post("/subjects", name="=Lab", target="75")
        self.post("/subjects/1/timetable", **{f"d{i}": "2" for i in range(7)})
        self.assertIn(b"All subjects", self.c.get("/").data)
        self.assertIn(b"lecture 2", self.c.get("/").data)
        self.post("/subjects/1/mark", status="absent", lecture="1")
        self.assertIn(b"already marked", self.post("/subjects/1/mark", status="absent", lecture="1").data)
        self.post("/subjects/1/mark", status="present", lecture="2")
        self.assertIn(b"1 of 2 classes attended", self.c.get("/").data)
        self.assertIn(b"Below target", self.c.get("/").data)
        page = self.c.get("/subjects/1?attend=2&miss=0").data
        self.assertIn(b"You would be at 75.0%", page)
        self.assertIn(b"<polyline", page)
        self.assertIn(b"'=Lab", self.c.get("/export.csv").data)
        self.post("/subjects/1/timetable")
        self.assertNotIn(b"All subjects", self.c.get("/").data)
        for url in ["/sw.js", "/static/manifest.json", "/static/icon-192.png"]:
            r = self.c.get(url)
            self.assertEqual(r.status_code, 200)
            r.close()

    def test_users_are_separate(self):
        self.post("/subjects", name="Secret", target="75")
        self.post("/subjects/1/mark", status="present")
        self.post("/logout")
        self.assertEqual(self.c.get("/").status_code, 302)
        self.t = self.token()
        self.assertIn(b"Wrong username", self.post("/login", username="asha", password="nope").data)
        self.post("/signup", username="ravi", password="password2")
        self.t = self.token()
        self.assertNotIn(b"Secret", self.c.get("/").data)
        self.assertNotIn(b"Secret", self.c.get("/export.csv").data)
        self.assertEqual(self.c.get("/subjects/1").status_code, 404)
        for url in ["/subjects/1/delete", "/subjects/1/mark", "/subjects/1/timetable", "/records/1/delete"]:
            self.assertEqual(self.post(url, status="absent").status_code, 404)

    def test_old_database_is_kept(self):
        path = os.path.join(tempfile.mkdtemp(), "old.db")
        with sqlite3.connect(path) as con:
            con.executescript("CREATE TABLE subjects (id INTEGER PRIMARY KEY, name TEXT UNIQUE, target INTEGER);"
                              "INSERT INTO subjects VALUES (1, 'OldSubject', 75);")
        self.c = create_app(path).test_client()
        self.t = self.token()
        self.assertIn(b"OldSubject", self.post("/signup", username="asha", password="password1").data)

    def test_flow(self):
        self.assertIn(b"Maths", self.post("/subjects", name="Maths", target="75").data)
        self.assertIn(b"already have", self.post("/subjects", name="maths", target="75").data)
        for bad in [("", "75"), ("X", "0"), ("X", "101"), ("X", "abc")]:
            self.assertIn(b"Enter a name", self.post("/subjects", name=bad[0], target=bad[1]).data)
        for status in ["present"] * 3 + ["absent"]:
            self.post("/subjects/1/mark", status=status)
        self.assertIn(b"75.0%", self.c.get("/").data)
        self.assertIn(b"Choose present", self.post("/subjects/1/mark", status="present", day="2999-01-01").data)
        self.assertIn(b"Choose present", self.post("/subjects/1/mark", status="x", day="bad").data)
        self.assertIn(b"100.0%", self.post("/records/4/delete").data)
        self.assertIn(b"Physics", self.post("/subjects/1", name="Physics", target="80").data)
        self.assertIn(b"Physics", self.c.get("/").data)
        self.assertNotIn(b"<script>x", self.post("/subjects", name="<script>x", target="75").data)
        self.post("/subjects/1/delete")
        self.assertEqual(self.c.get("/subjects/1").status_code, 404)
        self.assertEqual(self.post("/records/1/delete").status_code, 404)
        self.assertEqual(self.c.post("/subjects", data={"name": "Z"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
