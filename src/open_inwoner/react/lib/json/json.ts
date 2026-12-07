import type { z } from '../zod/zod';
import { parseWebComponentProps } from '../web-component/webcomponent-property-parser';

/**
 * Utility function to get JSON data from a <script type="application/json"> tag.
 * Useful for injecting Django-rendered JSON into React components.
 * @param id The HTML id of the script element
 * @returns The parsed JSON data or undefined if not found/invalid
 */
export function getJsonFromScriptTag<T = unknown>(id: string): T | undefined {
  const scriptElement = document.getElementById(id);
  if (!scriptElement?.textContent) {
    return undefined;
  }

  try {
    return JSON.parse(scriptElement.textContent) as T;
  } catch (error) {
    console.error('Failed to parse JSON:', scriptElement.textContent, error);
    return undefined;
  }
}

export interface ScriptDataValidation<Schema extends z.ZodType> {
  schema: Schema;
  /** For the error message */
  componentName: string;
}

/**
 * Get data from the JSON script tag `id`, or else from `data`, or null.
 *
 * Pass `validation` to parse the data like props: the loader only sees the
 * id, not the data in the script tag.
 */
export function usePropsOrScriptData<T>(data?: T, id?: string): T | null;
export function usePropsOrScriptData<Schema extends z.ZodType>(
  data: unknown,
  id: string | undefined,
  validation: ScriptDataValidation<Schema>
): z.output<Schema> | null;
export function usePropsOrScriptData(
  data?: unknown,
  id?: string,
  validation?: ScriptDataValidation<z.ZodType>
): unknown {
  if (!id && !data) return null;
  const props = id ? (getJsonFromScriptTag(id) ?? null) : (data ?? null);
  if (props === null || !validation) return props;

  return parseWebComponentProps(
    props,
    validation.schema,
    validation.componentName
  );
}
