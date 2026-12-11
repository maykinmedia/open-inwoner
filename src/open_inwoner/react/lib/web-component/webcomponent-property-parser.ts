/**
 * Web Component Property Parser
 *
 * Validates the props a web component receives (from Django-rendered HTML
 * attributes or JSON script tags) against a Zod schema.
 *
 * Behaviour depends on strict validation:
 * - Strict (development and tests): throws, so broken props are noticed
 *   immediately and unit, Storybook and end-to-end tests fail.
 * - Not strict (production): logs the error, reports it to Sentry (when
 *   available) and returns the unvalidated props so the page keeps working.
 */

import { z } from 'zod';

/**
 * Whether invalid props should throw.
 *
 * True for:
 * - Vitest (unit + Storybook test projects).
 * - The Vite dev server and Storybook.
 * - Django with `DEBUG=True` (`window.IS_DEV`).
 * - Django E2E tests (Playwright), locally and in CI (`window.STRICT_VALIDATION`,
 *   set by master.html when the `FRONTEND_STRICT_VALIDATION` setting is on).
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

/**
 * Error thrown when web component props don't match their schema.
 */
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

export interface ParseWebComponentPropsOptions {
  /** Tag name used in error messages and Sentry tags. */
  componentName?: string;
  /** Override strict validation detection (mainly for tests). */
  strict?: boolean;
}

/**
 * Validate web component props against a Zod object schema.
 *
 * @param props The raw props the component received.
 * @param schema The Zod object schema describing valid props.
 * @param options Optional component name and strict override.
 * @returns The parsed props (with Zod defaults/transforms applied). When not
 *   strict, invalid props are returned as-is after being reported.
 * @throws {WebComponentPropsError} When strict and the props are invalid.
 *
 * @example
 * ```ts
 * const ExampleSchema = z.object({ title: z.string(), count: z.number() });
 *
 * export default function Example(rawProps: IExampleProps) {
 *   const props = parseWebComponentProps(rawProps, ExampleSchema, {
 *     componentName: 'oip-example',
 *   });
 *   ...
 * }
 * ```
 */
export function parseWebComponentProps<Schema extends z.ZodObject>(
  props: unknown,
  schema: Schema,
  componentName = 'unknown',
  strict = isStrictValidation()
): z.output<Schema> {
  const result = schema.safeParse(props);
  if (result.success) return result.data;

  const error = new WebComponentPropsError(componentName, result.error);

  if (strict) throw error;

  console.error(error, props);

  // Fail silently: let the component render with what it got.
  return props as z.output<Schema>;
}
