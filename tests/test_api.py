import unittest
from app import create_app


class TestApiEndpoints(unittest.TestCase):

    def setUp(self):
        self.app = create_app("default")
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_server_time_api(self):
        response = self.client.get("/api/server-time")
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertIn("timestamp", data)
        self.assertIn("formatted_time", data)


if __name__ == "__main__":
    unittest.main()
