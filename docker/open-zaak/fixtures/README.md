# Open Zaak fixtures

`open_zaak_fixtures.json` is mounted into the Open Zaak containers as
`/app/fixtures` (see `docker/docker-compose.open-zaak.yml`) and loaded when they
start. It holds the API credentials Open Inwoner connects with, one catalogus
with four zaaktypen, and the cases (zaken) below.

## Cases per test user

The users are the Keycloak test users from `docker/keycloak/README.md`. A user
"has" a case when it has a rol on it; whether Open Inwoner then shows the case
still depends on the confidentiality level and zaaktype configuration, which is
what the `SEED-INTERN`, `SEED-VERTROUWELIJK` and `SEED-GEEN-INFORMEREN` cases
are for.

| Cases (`omschrijving`)                                                                                 | Identificatie               | Users that have them |
| ------------------------------------------------------------------------------------------------------ | --------------------------- | -------------------- |
| `SEED-VISIBLE`, `SEED-VISIBLE (finished)`, `SEED-INTERN`, `SEED-VERTROUWELIJK`, `SEED-GEEN-INFORMEREN` | `TESTZAAK-*`                | `bsn`                |
| _(empty)_, and no status                                                                               | `TESTZAAK-GEEN-STATUS`      | `bsn`                |
| `SEED-VISIBLE`, `SEED-VISIBLE (finished)`                                                              | `TESTZAAK-BSN2-*`           | `bsn2`               |
| `SEED-VISIBLE`, `SEED-VISIBLE (finished)`                                                              | `TESTZAAK-KVK-*`            | `kvk`, `vestiging`   |
| `SEED-INTERN`, `SEED-VERTROUWELIJK`, `SEED-GEEN-INFORMEREN`                                            | `TESTZAAK-KVK-*`            | `kvk`                |
| `SEED-VESTIGING` for vestiging `000037178598`                                                          | `TESTZAAK-KVK-000037178598` | `kvk`, `vestiging`   |
| `SEED-VESTIGING` for vestiging `000037178601`                                                          | `TESTZAAK-KVK-000037178601` | `kvk`, `vestiging2`  |
| `SEED-VISIBLE`, `SEED-VISIBLE (finished)`                                                              | `TESTZAAK-KVK2-*`           | `kvk2`               |

`bsnnew`, `bsnbrp`, `kvknew` and `vestigingnew` have no cases.

`TESTZAAK-GEEN-STATUS` is only listed when 'Show cases without status'
(`show_cases_without_status`) is enabled in the Open Zaak configuration of Open
Inwoner. It is disabled by default.

## How the roles are modelled

- A citizen is the initiator, as a rol with betrokkeneType `natuurlijk_persoon`
  and their BSN.
- A company is the initiator, as a rol with betrokkeneType
  `niet_natuurlijk_persoon` with its RSIN (`innNnpId`) and KvK number.
- A case for a branch is modelled the Open Zaak 1.20+ way: the same
  `niet_natuurlijk_persoon` rol also carries the branch's `vestigingsNummer`.
  There is no separate rol with betrokkeneType `vestiging`.

The stack fetches eHerkenning cases with the Open Zaak 1.20 query parameters
(`fetch_eherkenning_zaken_with_openzaak_120_params` in
`docker/setup_configuration/fixtures/openzaak_config.json.j2`), which filter on
`kvkNummer` and `vestigingsNummer`. Open Zaak applies all `rol__` filters in a
request to one and the same rol, which is why both numbers have to be on a
single rol. With the older parameters (`innNnpId` plus the `vestiging`
betrokkeneType) a branch login would never match a case, because no rol can be
both a `niet_natuurlijk_persoon` and a `vestiging`.

A user logged in for the company gets every case with its KvK number. A user
logged in for a branch only gets the cases whose rol also has that branch's
vestigingsnummer, so a branch's cases are always a subset of the company's.

Use `manage.py send_mock_notification` in Open Inwoner to post a notification
for one of these cases; see `docker/setup_configuration/fixtures/README.md`.
