import type { z } from 'zod';
import type { WebComponentDefinition } from './types';

/**
 * Definition input for `defineWebComponent`: a `WebComponentDefinition`
 * without `propNames`, which are derived from the (required) schema.
 */
export type SchemaWebComponentDefinition<
  T extends string,
  Schema extends z.ZodObject,
> = Omit<WebComponentDefinition<T, z.input<Schema>>, 'propNames' | 'schema'> & {
  schema: Schema;
};

/**
 * Define a web component whose props come from a Zod schema.
 *
 * The schema is the single source of truth:
 * - `propNames` (the observed attributes) are the schema's keys.
 * - The props type is `z.input<typeof Schema>`.
 * - The loader validates the props against the schema before every render.
 *
 * @example
 * ```ts
 * // constants.ts
 * export const ExamplePropsSchema = z.object({ title: z.string() });
 * export type IExampleProps = z.input<typeof ExamplePropsSchema>;
 *
 * export const EXAMPLE_DEFINITION = defineWebComponent({
 *   tagName: 'oip-example',
 *   schema: ExamplePropsSchema,
 *   importer: () => import('./Example'),
 * });
 * ```
 */
export function defineWebComponent<
  T extends string,
  Schema extends z.ZodObject,
>(
  definition: SchemaWebComponentDefinition<T, Schema>
): WebComponentDefinition<T, z.input<Schema>> & { schema: Schema } {
  return {
    ...definition,
    propNames: definition.schema.keyof().options,
  };
}
