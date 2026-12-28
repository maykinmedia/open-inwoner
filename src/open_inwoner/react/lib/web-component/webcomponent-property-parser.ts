import { z } from '../zod/zod';

/**
 * Whether invalid props throw: in Vitest, Storybook, the Vite dev server,
 * Django with `DEBUG=True` and with `FRONTEND_STRICT_VALIDATION` on (E2E).
 */
export function isStrictValidation(): boolean {
  const env = import.meta.env;
  return Boolean(
    env.MODE === 'test' ||
    env.VITEST ||
    env.DEV ||
    env.STORYBOOK ||
    window.IS_DEV ||
    window.STRICT_VALIDATION
  );
}

/** Thrown when web component props don't match their schema. */
export class WebComponentPropsError extends Error {
  readonly componentName: string;
  readonly issues: z.core.$ZodIssue[];

  constructor(componentName: string, zodError: z.ZodError) {
    super(
      `[web-component:${componentName}] invalid props:\n${z.prettifyError(zodError)}`
    );
    this.name = 'WebComponentPropsError';
    this.componentName = componentName;
    this.issues = zodError.issues;
  }
}

/**
 * Parse web component props with `schema`. Invalid props throw when strict;
 * otherwise they are logged and returned as-is, so the page keeps working.
 */
export function parseWebComponentProps<Schema extends z.ZodType>(
  props: unknown,
  schema: Schema,
  componentName = 'unknown',
  strict = isStrictValidation()
): z.output<Schema> {
  const result = schema.safeParse(props);
  if (result.success) return result.data;

  const error = new WebComponentPropsError(componentName, result.error);

  if (strict) throw error;

  // A string reads the same in every browser, for the E2E tests.
  console.error(error.message, props);
  return props as z.output<Schema>;
}
