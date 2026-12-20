# API de Estoque

- Use Python 3.11 ou superior, FastAPI e SQLite. Escreva o código e os commits em inglês, com documentação interativa em português e README bilíngue.
- Confira o saldo dentro da transação que grava a movimentação. Preserve a integridade entre o saldo e o histórico. Considere baixo apenas um saldo estritamente inferior ao mínimo.
- Use dados fictícios no modo de demonstração e bancos temporários nos testes. Preserve o banco de uso normal fora do Git.
- No Windows, execute `InventoryAPI.bat` ou `InventoryAPI.bat --check`. Rode `python -m unittest discover -s tests -v` na raiz. Publicação e merge exigem autorização explícita.
