import { z } from '@react/lib/zod/zod';

/**
 * A boolean, or the attribute value `"true"` or `"false"`, parsed to a boolean.
 * Unlike `z.coerce.boolean()`, `"false"` is false and other strings are invalid.
 */
export const booleanAttribute = () =>
  z.union([
    z.boolean(),
    z.enum(['true', 'false']).transform((value) => value === 'true'),
  ]);

/**
 * Props of a component with its data in a JSON script tag or in the props:
 * the id under `idKey`, or the data. The component validates the data itself
 * with `dataSchema`, through `usePropsOrScriptData`.
 */
export const jsonScriptProps = <
  Shape extends z.ZodRawShape,
  IdKey extends string,
>(
  dataSchema: z.ZodObject<Shape>,
  idKey: IdKey
) => {
  // `.partial()` keeps defaults, so a field with one is always set
  const dataKeys = Object.keys(dataSchema.shape).filter(
    (key) => !(dataSchema.shape[key] instanceof z.ZodDefault)
  );
  return dataSchema
    .partial()
    .extend({
      [idKey]: z.string().optional(),
    } as Record<IdKey, z.ZodOptional<z.ZodString>>)
    .refine(
      (props: Record<string, unknown>) =>
        props[idKey] !== undefined ||
        dataKeys.some((key) => props[key] !== undefined),
      { message: `Set ${idKey} or the data` }
    );
};
