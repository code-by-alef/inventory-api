import argparse
import socket
import tempfile
import threading
import webbrowser
from pathlib import Path

import httpx
import uvicorn
from fastapi import FastAPI

from .app import create_app


def run(app: FastAPI, *, check: bool) -> int:
    stop = threading.Event()
    passed = False
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        address = f"http://127.0.0.1:{port}"
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, access_log=False))

        def on_start():
            nonlocal passed
            while not server.started:
                if stop.wait(0.05):
                    return
            if not check:
                print(f"API de Estoque: {address}/docs (Ctrl+C para encerrar)", flush=True)
                webbrowser.open(address + "/docs")
                return
            try:
                with httpx.Client(base_url=address, timeout=8, trust_env=False) as client:
                    docs = client.get("/docs").raise_for_status()
                    schema = client.get("/openapi.json").raise_for_status().json()
                    low = client.get("/products/low-stock").raise_for_status().json()
                passed = (
                    "Swagger UI" in docs.text
                    and "/products/{product_id}/movements" in schema["paths"]
                    and [product["sku"] for product in low["items"]] == ["CAN-001"]
                )
                if passed:
                    print("InventoryAPI launcher check passed.", flush=True)
            except (httpx.HTTPError, ValueError, KeyError) as error:
                print(f"InventoryAPI launcher check failed: {error}", flush=True)
            finally:
                server.should_exit = True

        worker = threading.Thread(target=on_start, daemon=True)
        worker.start()
        try:
            server.run(sockets=[listener])
        except KeyboardInterrupt:
            return int(check)
        finally:
            stop.set()
            if check:
                worker.join(timeout=26)
    return int(not server.started or (check and not passed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Start the local Inventory API.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Open with fictional stationery store data")
    mode.add_argument("--check", action="store_true", help="Verify startup against a temporary database")
    args = parser.parse_args()
    if args.demo or args.check:
        with tempfile.TemporaryDirectory(prefix="inventory-api-") as folder:
            raise SystemExit(run(create_app(Path(folder) / "demo.sqlite3", seed_demo=True), check=args.check))
    raise SystemExit(run(create_app(), check=False))
