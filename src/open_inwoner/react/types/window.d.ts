/**
 * Custom globals on `window`.
 *
 * Set by the Django templates (see `master.html`) or by third-party scripts.
 * The frontend only reads them.
 */
declare global {
  interface Window {
    /** Set when Django runs with `DEBUG=True`. */
    IS_DEV?: boolean;
    /**
     * Set when the `FRONTEND_STRICT_VALIDATION` setting is on (dev and CI
     * settings only). Makes invalid web component props throw.
     */
    STRICT_VALIDATION?: boolean;
  }
}

export {};
