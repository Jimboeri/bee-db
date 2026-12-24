# bee-db
A system for keeping bee keeping records

## Developers

- Run the tests: `docker compose run --rm web python manage.py test --noinput`
- How to write tests, and the permission rules they check: [docs/dev/testing.md](docs/dev/testing.md)
- Retake the user guide's screenshots (dev stack running): `tools/screenshots/take.sh`. See [docs/dev/screenshots.md](docs/dev/screenshots.md)
- Check the docs build: `docker run --rm --user "$(id -u):$(id -g)" -v $PWD:/docs zensical/zensical:0.1.8 build --strict`
- Everything for developers: [docs/dev/overview.md](docs/dev/overview.md)
