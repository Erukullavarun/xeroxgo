import base64, unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from test_workflow import app

class DirectOwnerLogin(unittest.TestCase):
    def test_direct_login_owner_api_private_and_invite_retained(self):
        with patch("app.DEMO_ACCESS","fake-invitation-code"):
            seed,owner,guest=TestClient(app),TestClient(app),TestClient(app)
            authorization="Basic "+base64.b64encode(b"demo:fake-invitation-code").decode()
            credentials={"name":"Fictional direct shop","email":"direct-shop@example.invalid","password":"fake-owner-password-123"}
            self.assertEqual(seed.post("/api/register",headers={"authorization":authorization},json=credentials).status_code,200)
            self.assertEqual(owner.get("/owner",follow_redirects=False).status_code,200)
            self.assertEqual(owner.get("/static/app.js").status_code,200)
            self.assertEqual(owner.get("/api/owner").status_code,401)
            self.assertEqual(owner.post("/api/login",json={"email":credentials["email"],"password":"incorrect"}).status_code,401)
            self.assertEqual(owner.post("/api/login",json={"email":credentials["email"],"password":credentials["password"]}).status_code,200)
            shop=owner.get("/api/owner");self.assertEqual(shop.status_code,200)
            self.assertEqual(shop.json()["name"],credentials["name"])
            self.assertEqual(guest.get("/api/owner").status_code,401)
            self.assertEqual(guest.get("/api/owner/qr").status_code,401)
            self.assertEqual(guest.post("/api/register",json={"name":"Uninvited","email":"uninvited@example.invalid","password":"fake-password-123"}).status_code,401)
            self.assertEqual(guest.get("/s/"+shop.json()["slug"],follow_redirects=False).status_code,303)
            self.assertEqual(guest.get(shop.json()["customer_path"],follow_redirects=True).status_code,200)
            self.assertEqual(guest.get("/api/shop/"+shop.json()["slug"]).status_code,200)
            self.assertEqual(guest.get("/api/owner").status_code,401)
