# API de Estoque / Inventory API

[Português](#português) · [English](#english)

## Português

Uma papelaria pode registrar mercadorias recebidas e itens vendidos, consultar o saldo e conferir de onde veio cada alteração. A lista de estoque baixo ajuda a identificar os produtos que precisam ser verificados para reposição.

### Usar no Windows

Baixe e extraia o ZIP em [Releases](https://github.com/code-by-alef/inventory-api/releases) ou use uma cópia do repositório. Mantenha o lançador na pasta extraída com os demais arquivos.

1. Abra [InventoryAPI.bat](InventoryAPI.bat) com Python 3.11 ou superior. A primeira execução instala as dependências no ambiente virtual do projeto.
2. O navegador abre a documentação interativa em `/docs`. Se a aba não abrir, copie o endereço mostrado no terminal. O Swagger UI carrega seus arquivos de um CDN e precisa de internet para renderizar. Os endpoints operam no endereço local.
3. Para experimentar com dados fictícios, execute `InventoryAPI.bat --demo` no terminal. O banco da demonstração é temporário. No modo normal, os produtos ficam em `data/inventory.sqlite3`. Use `Ctrl+C` para encerrar.

### Experimente o fluxo da papelaria

Na demonstração, `GET /products/1` mostra o saldo de 42 cadernos e `GET /products/1/movements` mostra as entradas de 20 e 30 e a saída de 8. `GET /products/low-stock` lista a caneta, que está com 9 unidades para um mínimo de 10.

Para simular uma contagem física de 40 cadernos, experimente `POST /products/1/movements` com o exemplo **Conferência por contagem física** ou este JSON:

```json
{"type":"adjustment","counted_stock":40,"reason":"Contagem física de fim de dia"}
```

A movimentação registra o saldo anterior de 42, o novo saldo de 40 e a diferença de −2. Se o saldo já corresponder à contagem, a resposta informa que ele confere e o histórico fica sem uma nova movimentação.

| Operação | Endpoint |
| --- | --- |
| Cadastrar e listar produtos | `POST /products` e `GET /products` |
| Consultar produto e saldo | `GET /products/{product_id}` |
| Alterar estoque mínimo | `PUT /products/{product_id}/minimum-stock` |
| Listar produtos abaixo do mínimo | `GET /products/low-stock` |
| Registrar entrada, saída ou ajuste | `POST /products/{product_id}/movements` |
| Consultar o histórico | `GET /products/{product_id}/movements` |

Os SKUs mantêm zeros à esquerda e são comparados sem diferenciar maiúsculas de minúsculas. Cada entrada ou saída recebe `quantity` inteiro positivo. O ajuste recebe `counted_stock` inteiro a partir de zero. Os três tipos exigem `reason`. Uma saída acima do saldo retorna `409`. Um produto no valor exato do mínimo fica fora da lista de estoque baixo. Para navegar nas listas, use o `next_cursor` da resposta como parâmetro `cursor`.

### Testar

Em um ambiente virtual ativo, execute estes comandos na raiz:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m inventory_api.launcher --demo
```

O comando `InventoryAPI.bat --check` testa a inicialização usando um banco temporário e verifica a documentação e a lista de estoque baixo. A variável opcional `INVENTORY_DB` indica outro arquivo SQLite no modo normal.

## English

A stationery shop can register deliveries and sales, inspect the current balance and review the movement history. The low-stock list helps identify products that need a replenishment check.

### Run on Windows

Download and extract the ZIP from [Releases](https://github.com/code-by-alef/inventory-api/releases), or use a copy of the repository. Keep the launcher in the extracted folder alongside the application files.

1. Open [InventoryAPI.bat](InventoryAPI.bat) with Python 3.11 or later. On the first run, the launcher installs dependencies in the project's virtual environment.
2. The browser opens the interactive docs at `/docs`. If it does not open automatically, copy the address from the terminal. Swagger UI loads its assets from a CDN and requires internet access to render. API endpoints run locally.
3. Run `InventoryAPI.bat --demo` from a terminal to use fictional data in a temporary database. Regular mode stores products in `data/inventory.sqlite3`. Press `Ctrl+C` to stop the app.

### Try the stationery shop example

In demo mode, use `GET /products/1` to see 42 notebooks on hand and `GET /products/1/movements` for receipts of 20 and 30 and an issue of 8. `GET /products/low-stock` lists the pen with 9 units on hand against a minimum of 10.

To set the physical count to 40 notebooks, call `POST /products/1/movements` with:

```json
{"type":"adjustment","counted_stock":40,"reason":"End-of-day physical count"}
```

The movement records the previous balance of 42, the new balance of 40 and a delta of −2. If the stock already matches the count, the API reports the match and leaves the history as it was.

| Operation | Endpoint |
| --- | --- |
| Create and list products | `POST /products` and `GET /products` |
| View product and balance | `GET /products/{product_id}` |
| Set the minimum stock | `PUT /products/{product_id}/minimum-stock` |
| View products below the minimum | `GET /products/low-stock` |
| Record an entry, exit or adjustment | `POST /products/{product_id}/movements` |
| View movement history | `GET /products/{product_id}/movements` |

SKUs retain leading zeros and are compared without regard to case. Each entry or exit accepts a positive integer `quantity`. An adjustment accepts a nonnegative integer `counted_stock`. All three types require a `reason`. An exit above available stock returns `409`. Products with stock equal to their minimum stay outside the low-stock list. To navigate the lists, send the returned `next_cursor` as the next `cursor` parameter.

### Test

From the project root in an active virtual environment:

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m inventory_api.launcher --demo
```

Run `InventoryAPI.bat --check` to verify startup against a temporary database, including the interactive docs endpoint and the low-stock list. Set the optional `INVENTORY_DB` environment variable to use another SQLite file in regular mode.

## Licença / License

[MIT](LICENSE) · [Changelog](CHANGELOG.md) · [Security policy](SECURITY.md)
