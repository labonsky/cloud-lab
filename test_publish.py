import unittest
from publish import sync, wrap, documents


class PublisherTest(unittest.TestCase):
    def setUp(self):
        self.pages = {}
        self.docs = documents()

    def api(self, method, path, data=None):
        if path == "books/1":
            return {"id": 1, "name": "OPCP Homelab", "contents": [
                {"type": "page", "name": p["name"], "id": i} for i, p in self.pages.items()]}
        if method == "POST":
            self.pages[len(self.pages)+1] = data
        elif method == "PUT":
            self.pages[int(path.split("/")[1])].update(data)
        else:
            return self.pages[int(path.split("/")[1])]

    def test_roundtrip(self):
        self.assertEqual(sync(self.api, 1, self.docs), len(self.docs))
        self.assertFalse(self.pages)
        sync(self.api, 1, self.docs, True)
        self.pages[1]["markdown"] = self.pages[1]["markdown"].replace("\n", "\r\n")
        self.assertEqual(sync(self.api, 1, self.docs, True), 0)
        self.docs[next(iter(self.docs))] = wrap("New evidence")
        self.assertEqual(sync(self.api, 1, self.docs, True), 1)
        self.assertEqual(sync(self.api, 1, self.docs), 0)

    def test_conflict(self):
        sync(self.api, 1, self.docs, True)
        self.pages[1]["markdown"] += "manual change"
        with self.assertRaises(ValueError):
            sync(self.api, 1, self.docs, True)

    def test_removal(self):
        sync(self.api, 1, self.docs, True)
        self.docs.popitem()
        with self.assertRaises(ValueError):
            sync(self.api, 1, self.docs, True)
