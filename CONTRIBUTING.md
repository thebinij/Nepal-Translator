# Contributing

1. Fork and create a branch.
2. Make one focused change, with tests.
3. Run the tests.
4. Open a pull request and add a line to `CHANGELOG.md` for user-visible changes.

## Tests

API (Python 3.11):

```sh
cd apps/api
pip install "fastapi>=0.115,<1" "httpx>=0.28,<1"
python -m unittest -v
```

Web (Node 22):

```sh
cd apps/web
npm install
npm test
```

For frontend development, start the API with `docker compose up -d api`, then run `npm run dev` in `apps/web`.

## Translation quality

Reports from fluent speakers are welcome. Include the English input, the output, the expected translation and the language.

Contributions are licensed under [MIT](LICENSE). Follow the [Code of Conduct](CODE_OF_CONDUCT.md).
