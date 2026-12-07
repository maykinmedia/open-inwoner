import type { z } from 'zod';
import type { WebComponentDefinition } from './types';

/** The element takes the schema's input, the component gets its output */
export type SchemaWebComponentDefinition<
  T extends string,
  Schema extends z.ZodObject,
> = WebComponentDefinition<T, z.input<Schema>, z.output<Schema>> & {
  schema: Schema;
};

/**
 * Define a web component whose props come from a Zod schema. The `propNames`
 * default to the schema's keys, and the loader validates the props with it.
 */
export function defineWebComponent<
  T extends string,
  Schema extends z.ZodObject,
>(
  definition: SchemaWebComponentDefinition<T, Schema>
): SchemaWebComponentDefinition<T, Schema> {
  return {
    ...definition,
    propNames: definition.propNames
      ? definition.propNames
      : definition.schema.keyof().options,
  };
}
