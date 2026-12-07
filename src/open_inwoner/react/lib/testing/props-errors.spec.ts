import { describe, expect, it } from 'vitest';
import { z } from 'zod';
import { WebComponentPropsError } from '../web-component/webcomponent-property-parser';
import { collectWebComponentPropsErrors } from './props-errors';

const schema = z.object({ title: z.string() });

const dispatchError = (error: Error) => {
  const event = new ErrorEvent('error', { error, cancelable: true });
  window.dispatchEvent(event);
  return event;
};

describe('collectWebComponentPropsErrors', () => {
  it('collects thrown props errors and marks them as handled', () => {
    const propsErrors = collectWebComponentPropsErrors();
    const event = dispatchError(
      new WebComponentPropsError(
        'oip-example',
        schema.safeParse({ title: 1 }).error as z.ZodError
      )
    );
    propsErrors.stop();

    expect(propsErrors.thrown).toHaveLength(1);
    expect(propsErrors.thrown[0].componentName).toBe('oip-example');
    expect(event.defaultPrevented).toBe(true);
  });

  it('ignores other errors', () => {
    const propsErrors = collectWebComponentPropsErrors();
    const event = dispatchError(new Error('other'));
    propsErrors.stop();

    expect(propsErrors.thrown).toEqual([]);
    expect(event.defaultPrevented).toBe(false);
  });

  it('stops collecting when stopped', () => {
    const propsErrors = collectWebComponentPropsErrors();
    propsErrors.stop();

    // The error is no longer handled by the collector: handle it here, so
    // Vitest doesn't report it as unhandled.
    const handle = (event: ErrorEvent) => event.preventDefault();
    window.addEventListener('error', handle);
    dispatchError(
      new WebComponentPropsError(
        'oip-example',
        schema.safeParse({ title: 1 }).error as z.ZodError
      )
    );
    window.removeEventListener('error', handle);

    expect(propsErrors.thrown).toEqual([]);
  });
});
