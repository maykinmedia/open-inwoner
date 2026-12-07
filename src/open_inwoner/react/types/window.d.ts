/** Globals set by `master.html` */
declare global {
  interface Window {
    /** Set when Django runs with `DEBUG=True`. */
    IS_DEV?: boolean;
    /** Set by `FRONTEND_STRICT_VALIDATION`: invalid web component props throw */
    STRICT_VALIDATION?: boolean;
  }
}

export {};
