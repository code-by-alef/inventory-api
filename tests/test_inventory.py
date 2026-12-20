import asyncio
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

import httpx

from inventory_api.app import create_app
from inventory_api.schemas import MAX_STOCK


class InventoryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = tempfile.TemporaryDirectory(prefix="inventory-tests-")
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "inventory.sqlite3"
        self.client = await self.client_for(create_app(self.path))

    async def client_for(self, app):
        lifespan = app.router.lifespan_context(app)
        await lifespan.__aenter__()
        self.addAsyncCleanup(lifespan.__aexit__, None, None, None)
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1")
        self.addAsyncCleanup(client.aclose)
        return client

    async def create(self, sku="001", minimum=10):
        response = await self.client.post("/products", json={
            "sku": sku, "name": "Caderno", "minimum_stock": minimum,
        })
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["stock"], 0)
        return response.json()["id"]

    async def move(self, product, kind, amount, reason="Movimentação de teste"):
        field = "counted_stock" if kind == "adjustment" else "quantity"
        return await self.client.post(f"/products/{product}/movements", json={
            "type": kind, field: amount, "reason": reason,
        })

    async def test_creates_and_lists_products_with_case_insensitive_unique_sku(self):
        product = await self.create(" 001-A ")
        duplicate = await self.client.post("/products", json={"sku": "001-a", "name": "Outro"})
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.json()["detail"]["code"], "duplicate_sku")
        products = (await self.client.get("/products")).json()
        self.assertEqual(products["items"], [{
            "id": product, "sku": "001-A", "name": "Caderno", "stock": 0, "minimum_stock": 10,
        }])
        self.assertEqual((await self.client.get("/products/999")).status_code, 404)

    async def test_movements_keep_balance_and_history_and_reject_excess(self):
        product = await self.create()
        for kind, amount in (("entry", 20), ("entry", 30), ("exit", 8)):
            self.assertEqual((await self.move(product, kind, amount)).status_code, 201)
        excess = await self.move(product, "exit", 43)
        self.assertEqual(excess.status_code, 409)
        self.assertEqual(excess.json()["detail"]["code"], "insufficient_stock")
        self.assertEqual((await self.client.get(f"/products/{product}")).json()["stock"], 42)
        history = (await self.client.get(f"/products/{product}/movements")).json()["items"]
        self.assertEqual([(item["previous_stock"], item["delta"], item["new_stock"]) for item in history],
                         [(50, -8, 42), (20, 30, 50), (0, 20, 20)])
        self.assertTrue(all(item["created_at"].endswith("Z") for item in history))

    async def test_adjustments_use_physical_count_reason_and_allow_zero(self):
        product = await self.create()
        await self.move(product, "entry", 42)
        for amount, reason in ((40, "   "), (-1, "Contagem inválida")):
            self.assertEqual((await self.move(product, "adjustment", amount, reason)).status_code, 422)
        adjusted = await self.move(product, "adjustment", 40, "Contagem física do balcão")
        self.assertEqual(adjusted.status_code, 201)
        movement = adjusted.json()["movement"]
        self.assertEqual((movement["previous_stock"], movement["delta"], movement["new_stock"],
                          movement["reason"]), (42, -2, 40, "Contagem física do balcão"))
        matched = await self.move(product, "adjustment", 40)
        self.assertEqual(matched.status_code, 200)
        self.assertIsNone(matched.json()["movement"])
        self.assertEqual((await self.move(product, "adjustment", 0)).json()["product"]["stock"], 0)
        history = (await self.client.get(f"/products/{product}/movements")).json()["items"]
        self.assertEqual([item["delta"] for item in history], [-40, -2, 42])

    async def test_low_stock_is_strict_and_minimum_can_change(self):
        product = await self.create(minimum=10)
        await self.move(product, "entry", 10)
        self.assertEqual((await self.client.get("/products/low-stock")).json()["items"], [])
        await self.move(product, "exit", 1)
        self.assertEqual((await self.client.get("/products/low-stock")).json()["items"][0]["id"], product)
        updated = await self.client.put(f"/products/{product}/minimum-stock", json={"minimum_stock": 9})
        self.assertEqual((updated.status_code, updated.json()["minimum_stock"]), (200, 9))
        self.assertEqual((await self.client.get("/products/low-stock")).json()["items"], [])

    async def test_concurrent_exits_serialize_and_do_not_oversell(self):
        product = await self.create()
        await self.move(product, "entry", 5)
        responses = await asyncio.gather(self.move(product, "exit", 4), self.move(product, "exit", 4))
        self.assertEqual(sorted(response.status_code for response in responses), [201, 409])
        self.assertEqual((await self.client.get(f"/products/{product}")).json()["stock"], 1)
        history = (await self.client.get(f"/products/{product}/movements")).json()["items"]
        self.assertEqual([item["delta"] for item in history], [-4, 5])

    async def test_history_write_failure_rolls_back_stock_update(self):
        product = await self.create()
        await self.move(product, "entry", 5)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""
                CREATE TRIGGER block_exit BEFORE INSERT ON movements WHEN NEW.type = 'exit'
                BEGIN SELECT RAISE(ABORT, 'forced failure'); END
            """)
        response = await self.move(product, "exit", 2)
        self.assertEqual(response.status_code, 503)
        self.assertEqual((await self.client.get(f"/products/{product}")).json()["stock"], 5)
        history = (await self.client.get(f"/products/{product}/movements")).json()["items"]
        self.assertEqual([item["delta"] for item in history], [5])

    async def test_validates_quantities_types_and_maximum_stock(self):
        product = await self.create()
        for invalid in (0, -1, "1", 1.5, True, MAX_STOCK + 1):
            self.assertEqual((await self.move(product, "entry", invalid)).status_code, 422)
        self.assertEqual((await self.move(product, "adjustment", MAX_STOCK)).status_code, 201)
        overflow = await self.move(product, "entry", 1)
        self.assertEqual((overflow.status_code, overflow.json()["detail"]["code"]), (409, "stock_limit"))
        self.assertEqual((await self.move(999, "entry", 1)).status_code, 404)

    async def test_pagination_and_reopening_the_database(self):
        product = await self.create()
        later = await self.create("002")
        for amount in (1, 2, 3):
            await self.move(product, "entry", amount)
        restarted = await self.client_for(create_app(self.path))
        first_page = (await restarted.get("/products?limit=1")).json()
        second_page = (await restarted.get("/products", params={"limit": 1, "cursor": first_page["next_cursor"]})).json()
        self.assertEqual((first_page["items"][0]["stock"], second_page["items"][0]["id"]), (6, later))
        self.assertIsNone(second_page["next_cursor"])
        url = f"/products/{product}/movements"
        first = (await restarted.get(url, params={"limit": 2})).json()
        second = (await restarted.get(url, params={"limit": 2, "cursor": first["next_cursor"]})).json()
        self.assertEqual([item["delta"] for item in first["items"] + second["items"]], [3, 2, 1])
        self.assertIsNone(second["next_cursor"])

    async def test_demo_is_separate_and_documents_all_movement_types(self):
        sample = await self.client_for(create_app(self.path.with_name("demo.sqlite3"), seed_demo=True))
        self.assertEqual((await sample.get("/")).headers["location"], "/docs")
        self.assertIn("Swagger UI", (await sample.get("/docs")).text)
        schema = (await sample.get("/openapi.json")).json()
        movement = schema["paths"]["/products/{product_id}/movements"]["post"]
        examples = movement["requestBody"]["content"]["application/json"]["examples"]
        self.assertEqual({example["value"]["type"] for example in examples.values()}, {"entry", "exit", "adjustment"})
        low = (await sample.get("/products/low-stock")).json()["items"]
        self.assertEqual([(item["sku"], item["stock"]) for item in low], [("CAN-001", 9)])
        self.assertEqual((await self.client.get("/products")).json()["items"], [])
