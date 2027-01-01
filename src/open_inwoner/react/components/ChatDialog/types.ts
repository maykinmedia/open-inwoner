/**
 * Types for the Mijn Gesprekken JSON from the backend.
 * Mirror of open_inwoner/gesprekken/view_models.py (msgspec, camelCase).
 * Dates are ISO 8601 strings, UUIDs are strings.
 */

export type GesprekStatus = 'open' | 'closed';

/** Whose turn it is */
export type GesprekAwaiting = 'gemeente' | 'inwoner';

export interface IVerzenderWeergave {
  name: string;
  isOwn: boolean;
}

export interface IBijlageWeergave {
  /** Display name */
  title: string;
  filename: string | null;
  /** In bytes */
  size: number | null;
  downloadUrl: string;
}

export interface IBijdrageWeergave {
  uuid: string;
  text: string;
  sentAt: string;
  isAutomatic: boolean;
  verzender: IVerzenderWeergave;
  bijlagen: IBijlageWeergave[];
}

export interface IZaakSamenvatting {
  title: string;
  identification: string;
  url: string;
}

interface IGesprekWeergaveBase {
  onderwerp: string;
  status: GesprekStatus;
  awaiting: GesprekAwaiting | null;
  startedAt: string;
  endedAt: string | null;
}

/** One item in #gesprekken-data (zaak detail page) */
export interface IGesprekInLijstWeergave extends IGesprekWeergaveBase {
  url: string;
}

/** #gesprek-data (gesprek detail page) */
export interface IGesprekWeergave extends IGesprekWeergaveBase {
  zaak: IZaakSamenvatting;
  bijdragen: IBijdrageWeergave[];
}
