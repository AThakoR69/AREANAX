import unittest
from app import create_app


class TestAdminProtection(unittest.TestCase):

    def setUp(self):
        self.app = create_app("default")
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_admin_route_protection(self):
        resp = self.client.get("/admin/dashboard", follow_redirects=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/admin/login", resp.headers["Location"])


if __name__ == "__main__":
    unittest.main()
