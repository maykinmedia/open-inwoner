import { WebComponentPropsError } from '../web-component/webcomponent-property-parser';

export interface WebComponentPropsErrors {
  thrown: WebComponentPropsError[];
  stop: () => void;
}

/**
 * Collect the props errors of web components until `stop()`.
 *
 * A web component renders in `connectedCallback`, so its errors don't reach
 * the code that added it but go to `window` as `error` events. They are marked
 * as handled, so Vitest doesn't fail on them.
 */
export function collectWebComponentPropsErrors(): WebComponentPropsErrors {
  const thrown: WebComponentPropsError[] = [];

  const onError = (event: ErrorEvent) => {
    if (!(event.error instanceof WebComponentPropsError)) return;
    thrown.push(event.error);
    event.preventDefault();
  };
  window.addEventListener('error', onError);

  return {
    thrown,
    stop: () => window.removeEventListener('error', onError),
  };
}
