# Fixtures loaded alongside `setup_configuration`

Eight unrelated things live here, all loaded by `bin/setup_configuration.sh`
right after `manage.py setup_configuration` (and mirrored in
`bin/stack.sh up --localhost`):

## `openzaak_config.json`

ZGW catalogue configuration -- `CatalogusConfig`/`ZaakTypeConfig`/
`ZaakType*TypeConfig` rows for the catalogue seeded by
`docker/open-zaak/fixtures/open_zaak_fixtures.json`. Generated from
`openzaak_config.json.j2`; do not hand-edit, run
`python bin/generate_setup_configuration.py` and commit the result instead.

The question form on the case detail page (`contact_form_enabled`) is enabled
for `SEED-VISIBLE` and `SEED-GEEN-INFORMEREN`, the zaaktypen whose cases are
visible to users. Submitted questions are registered in Open Klant and also sent
by email, which ends up in Mailpit (http://localhost:8025).

## `samenwerken.json`

Demo data for the "Samenwerken" (collaborative planning) page, which has no
satellite service of its own -- `PlanTemplate`/`ActionTemplate`/`Plan`/`Action`
all live in Open Inwoner's own database, so unlike every other page there is
nothing for a `setup_configuration` step to point at a `Service`. Not templated:
it contains no service addresses, so the same file is used in Docker and host
mode.

Contents:

- two users who are each other's contact: a begeleider (`begeleider@user.nl` /
  `samenwerken`) and the citizen, keyed by BSN `111222333` -- the same BSN the
  Keycloak `bsn` user logs in with, and that `docker/openklant/fixtures/db.json`
  and `docker/openafval/fixtures/db.json` already use. The citizen has a real
  name and email, so `bsn` is pre-registered and skips the "necessary fields"
  form on first login. The email is also marked as verified, which "Mijn
  afspraken" requires before it asks the Qmatic mock (`docker/qmatic-mock/`) for
  appointments. The Keycloak `bsnnew` (BSN `444555666`) has no counterpart here
  and starts blank;
- two `PlanTemplate`s ("Schuldhulpverlening", "Re-integratie naar werk"), each
  with two `ActionTemplate`s, so `collaborate:plan_choose_template` has
  something to offer;
- one open plan with three actions (one per `StatusChoices` value) and one
  finished plan, both with the begeleider and the citizen as `plan_contacts`;
- a short back-and-forth `Message` conversation between the same two users,
  backing the "Berichten" (inbox) page -- it has no satellite service either.

Log in via DigiD as `bsn`/`bsn` and open "Samenwerken" or "Berichten" to see
them.

## `acties.json`

Demo data for the "Openstaande acties" homepage plugin (`UserFeedPlugin`), which
-- like `samenwerken.json` -- has no satellite service of its own:
`FeedItemData` lives in Open Inwoner's own database. Not templated, for the same
reason as `samenwerken.json`. Loaded after `samenwerken.json`, since it
references the citizen user (pk `9002`) defined there.

Contents: three `message_simple` feed items for that same citizen, of the kind
normally created by `userfeed.hooks.common.simple_message()` for
development/debugging -- a profile-completion reminder, an appointment reminder,
and a new-message notification.

Log in via DigiD as `bsn`/`bsn` and open the homepage to see them under
"Openstaande acties".

## `digid.json`

A second pre-registered citizen, BSN `123456782`, matching the Keycloak `bsn2`
user (see `docker/keycloak/README.md`). Like the citizen in `samenwerken.json`
it has a name and a verified email address, so logging in skips the registration
("necessary fields") form, but none of the demo data in this directory belongs
to it. Not templated, for the same reason as `samenwerken.json`.

The Keycloak `bsnnew` and `bsnbrp` users have no counterpart here and start
blank; `bin/setup_configuration.sh` removes any user with their BSN when it
seeds. `bsnbrp` (BSN `999993847`) is in the test set of the BRP mock, so its
name and address are filled in from there on first login.

## `eherkenning.json`

Four pre-registered eHerkenning users, matching the Keycloak users of the same
name (see `docker/keycloak/README.md`), so logging in with them skips the
registration ("necessary fields") form:

- `kvk`: KvK `68750110` without a vestiging;
- `vestiging`: KvK `68750110` with vestiging `000037178598`;
- `vestiging2`: KvK `68750110` with vestiging `000037178601`;
- `kvk2`: KvK `68727720` without a vestiging.

All have a verified email address, and an unusable password (they can only log
in through eHerkenning). `company_name` is pre-filled, but is refreshed from the
KvK sandbox on every login. Not templated, for the same reason as
`samenwerken.json`.

`rsin` is pre-filled as well (`857587973` for KvK `68750110`, `857567433` for
KvK `68727720`), so nothing that fetches by RSIN depends on the KvK sandbox
being reachable. "Mijn zaken" itself fetches by KvK and vestigingsnummer, using
the Open Zaak 1.20 query parameters. See `docker/open-zaak/fixtures/README.md`
for the cases each user has.

The Keycloak `kvknew` and `vestigingnew` users (KvK `69599084`) have no
counterpart here and start blank; `bin/setup_configuration.sh` removes any user
with that KvK when it seeds.

## `notifications.json`

A `Subscription` (plus a placeholder `zgw_consumers.Service` for its required
`notifications_api_config`/NRC FK) for the ZGW notifications webhook at
`/api/openzaak/notifications/webhook/zaken`. There's no real Notifications API
in this stack, so nothing ever calls `Subscription.register()` against it --
this only exists so the webhook's JWT auth has a `client_id`/`secret` to
validate against. Not templated, for the same reason as `samenwerken.json`.

Use it with `manage.py send_mock_notification --resource status`, which
auto-discovers a real seeded zaak/status for BSN `111222333` and posts a
notification for it through the real webhook -- see that command's `--help` for
posting notifications for other zaken/resources, or generating malformed ones to
test rejection.

## `oip_banner.jpg`

The homepage banner image. Not a fixture: `data.yaml` points
`cms_pages_config.homepage.banner_image` at it, and `setup_configuration`
uploads it to the media library (once -- an image with the same name and content
is reused) and places it in the homepage's banner image slot.

## `producten.json`

A minimal set of products and categories for the "Onderwerpen" page, which --
like `samenwerken.json` -- live in Open Inwoner's own database. Two root
categories ("Werk en inkomen" with a child "Schulden", and "Zorg en welzijn")
and three published products, each in one category. No images or content, so the
pages render without any filer files.

It also has two `ProductLocation`s in Utrecht, linked to those products, for the
homepage map (`cms_pages_config.homepage.product_locations` in `data.yaml`) and
the products' location lists. Their `geometry` is set directly, so loading them
doesn't need the PDOK geocoder that saving one through the admin uses.

It also has four general FAQ questions (no category or product), so the FAQ page
(`cms_pages_config.faq` in `data.yaml`) has something to list. Their `order` is
set directly, as `loaddata` skips the save that would number them.

## `superuser.json`

Local superuser `admin` / `admin`. Development only.

## Load fixtures manually

```bash
docker compose exec web src/manage.py loaddata /app/setup_configuration/fixtures/superuser.json
docker compose exec web src/manage.py loaddata /app/setup_configuration/fixtures/samenwerken.json
docker compose exec web src/manage.py loaddata /app/setup_configuration/fixtures/acties.json
docker compose exec web src/manage.py loaddata /app/setup_configuration/fixtures/notifications.json
docker compose exec web src/manage.py loaddata /app/setup_configuration/fixtures/producten.json
docker compose exec web src/manage.py loaddata /app/setup_configuration/fixtures/digid.json
docker compose exec web src/manage.py loaddata /app/setup_configuration/fixtures/eherkenning.json
```

or, for `up --localhost`:

```bash
python src/manage.py loaddata docker/setup_configuration/fixtures/superuser.json
python src/manage.py loaddata docker/setup_configuration/fixtures/samenwerken.json
python src/manage.py loaddata docker/setup_configuration/fixtures/acties.json
python src/manage.py loaddata docker/setup_configuration/fixtures/notifications.json
python src/manage.py loaddata docker/setup_configuration/fixtures/producten.json
python src/manage.py loaddata docker/setup_configuration/fixtures/digid.json
python src/manage.py loaddata docker/setup_configuration/fixtures/eherkenning.json
```
