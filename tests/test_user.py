import unittest
from app import create_app


class TestUserRoutes(unittest.TestCase):

    def setUp(self):
        self.app = create_app("default")
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_public_pages(self):
        r1 = self.client.get("/")
        self.assertEqual(r1.status_code, 200)

        r2 = self.client.get("/faq")
        self.assertEqual(r2.status_code, 200)

        r3 = self.client.get("/about")
        self.assertEqual(r3.status_code, 200)


if __name__ == "__main__":
    unittest.main()
