import type {
  IBijdrageWeergave,
  IGesprekInLijstWeergave,
  IGesprekWeergave,
  IZaakSamenvatting,
} from './types';

/**
 * Mock data for stories and tests.
 * Same shape as #gesprek-data and #gesprekken-data from the backend.
 */

export const MOCK_ZAAK: IZaakSamenvatting = {
  title: 'Aanvraag bijzondere bijstand',
  identification: 'ZAAK-2026-0000004503',
  url: '/mijn-aanvragen/ZAAK-2026-0000004503/status/',
};

export const MOCK_BIJDRAGEN: IBijdrageWeergave[] = [
  {
    uuid: '0b1f7c2e-1d4a-4c3e-9a51-2f6d8e7a1b01',
    text: 'Uw gesprek is gestart. U krijgt binnen 5 werkdagen een reactie.',
    sentAt: '2026-08-31T09:12:00+02:00',
    isAutomatic: true,
    verzender: { name: 'Gemeente Voorbeeld', isOwn: false },
    bijlagen: [],
  },
  {
    uuid: '0b1f7c2e-1d4a-4c3e-9a51-2f6d8e7a1b02',
    text: 'Mijn wasmachine is kapot.\n\nKunt u mij laten weten wat de volgende stap is?',
    sentAt: '2026-08-31T09:10:00+02:00',
    isAutomatic: false,
    verzender: { name: 'J. de Vries', isOwn: true },
    bijlagen: [
      {
        title: 'Foto wasmachine',
        filename: 'wasmachine.png',
        size: 233472,
        downloadUrl:
          '/mijn-aanvragen/bijlage/0b1f7c2e-0000-0000-0000-000000000001/',
      },
    ],
  },
  {
    uuid: '0b1f7c2e-1d4a-4c3e-9a51-2f6d8e7a1b03',
    text: 'Bedankt voor uw bericht.\nWij hebben ook een offerte nodig voor een nieuwe wasmachine.',
    sentAt: '2026-09-02T14:30:00+02:00',
    isAutomatic: false,
    verzender: { name: 'Gemeente Voorbeeld', isOwn: false },
    bijlagen: [
      {
        title: 'Uitleg bijzondere bijstand',
        filename: null,
        size: null,
        downloadUrl:
          '/mijn-aanvragen/bijlage/0b1f7c2e-0000-0000-0000-000000000002/',
      },
    ],
  },
  {
    uuid: '0b1f7c2e-1d4a-4c3e-9a51-2f6d8e7a1b04',
    text: 'Hierbij de offerte.',
    sentAt: '2026-09-03T08:05:00+02:00',
    isAutomatic: false,
    verzender: { name: 'J. de Vries', isOwn: true },
    bijlagen: [
      {
        title: 'offerte-wasmachine.pdf',
        filename: 'offerte-wasmachine.pdf',
        size: 1048576,
        downloadUrl:
          '/mijn-aanvragen/bijlage/0b1f7c2e-0000-0000-0000-000000000003/',
      },
    ],
  },
];

/** Open gesprek: form is shown, gemeente's turn */
export const MOCK_GESPREK: IGesprekWeergave = {
  onderwerp: 'Vraag over mijn aanvraag',
  status: 'open',
  awaiting: 'gemeente',
  startedAt: '2026-08-31T09:10:00+02:00',
  endedAt: null,
  zaak: MOCK_ZAAK,
  bijdragen: MOCK_BIJDRAGEN,
};

/** Closed gesprek: no form */
export const MOCK_GESPREK_CLOSED: IGesprekWeergave = {
  ...MOCK_GESPREK,
  status: 'closed',
  awaiting: null,
  endedAt: '2026-09-10T16:00:00+02:00',
};

/** Gesprek without bijdragen (edge case) */
export const MOCK_GESPREK_EMPTY: IGesprekWeergave = {
  ...MOCK_GESPREK,
  awaiting: null,
  bijdragen: [],
};

/** #gesprekken-data on the zaak detail page */
export const MOCK_GESPREKKEN: IGesprekInLijstWeergave[] = [
  {
    url: '/mijn-aanvragen/ZAAK-2026-0000004503/gesprekken/1/',
    onderwerp: 'Vraag over mijn aanvraag',
    status: 'open',
    awaiting: 'gemeente',
    startedAt: '2026-08-31T09:10:00+02:00',
    endedAt: null,
  },
  {
    url: '/mijn-aanvragen/ZAAK-2026-0000004503/gesprekken/2/',
    onderwerp: 'Ontbrekende documenten',
    status: 'closed',
    awaiting: null,
    startedAt: '2026-07-14T10:30:00+02:00',
    endedAt: '2026-07-20T12:00:00+02:00',
  },
];
