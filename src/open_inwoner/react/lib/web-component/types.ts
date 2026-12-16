/**
 * Web Component Type Definitions
 *
 * Core types used throughout the web component system.
 * These types are foundational and have no dependencies on the registry.
 */

import { AnyComponent as AC, ComponentChildren } from 'preact';
import { WEB_COMPONENT_REGISTRY } from './registry';
import { KebabCasedProperties } from 'type-fest';
import { RegisterOptions } from '@maykinmedia/preact-custom-element';
import type { z } from 'zod';

/**
 * Context object passed to plugin hooks
 * Contains information about the component being loaded
 */
export interface WebComponentContext {
  /** The web component tag name (e.g., 'action-list') */
  componentName: string;
  /** The HTML element instance */
  element: HTMLElement;
}

/**
 * Function signature for plugin lifecycle hooks
 */
export type WebComponentLoadHook = (
  context: WebComponentContext,
  error?: Error
) => Promise<void> | void;

/**
 * Plugin interface for extending web component behavior
 * Plugins can hook into the loading lifecycle
 */
export interface WebComponentPlugin {
  /** Unique plugin identifier */
  readonly name: string;
  /**
   * Hook called before the web component is defined/loaded
   */
  beforeLoad?: WebComponentLoadHook;
  /**
   * Hook called after the web component is defined/loaded
   */
  afterLoad?: WebComponentLoadHook;
  /**
   * Hook called when an error occurs during loading
   */
  onError?: WebComponentLoadHook;
}

/**
 * Extra options for web component registration
 */
export type ExtraWebComponentRegisterOptions = {
  /**
   * Whether to automatically wrap the component with IntlProvider for i18n support
   * @default false
   */
  i18n?: boolean;
};

/**
 * Extended options for web component registration
 * Supports both shadow DOM and light DOM configurations
 */
export type WebComponentRegisterOptions = ExtraWebComponentRegisterOptions &
  RegisterOptions;

/**
 * Web component definition with full configuration
 * Define this in each component's constants.ts file
 *
 * @example
 * ```ts
 * export const EXAMPLE_DEFINITION: WebComponentDefinition<IExampleProps, "oip-example"> = {
 *   tagName: 'oip-example',
 *   propNames: ['data', 'dataId'],
 *   options: { shadow: false },
 *   schema: ExamplePropsSchema,
 *   importer: () => import('./Example'),
 * };
 * ```
 */
/**
 * `P` are the props on the element, `ComponentProps` those the component
 * receives: they differ when a `schema` parses them.
 */
export interface WebComponentDefinition<
  T extends string,
  P = {},
  ComponentProps = P,
> {
  /** The custom element tag name */
  tagName: T;
  /** Array of prop names to expose as HTML attributes */
  propNames?: (keyof P)[];
  /** Registration options (shadow DOM, i18n, etc.) */
  options?: WebComponentRegisterOptions;
  /** Validates the props before every render (see `defineWebComponent`) */
  schema?: z.ZodObject;
  /** Dynamic import function for lazy loading */
  importer: () => Promise<{ default: AC<ComponentProps> }>;
  /**
   * Sub-components are used when a web-component renders other web-components.
   * This allows the loader to register these sub-components.
   */
  subComponents?: WebComponentTagName[];
}

/** Any definition, for code like the loader that only passes props through */
export type AnyWebComponentDefinition = WebComponentDefinition<
  string,
  any,
  any
>;

/**
 * Valid web component tag names - derived from the registry keys
 */
export type WebComponentTagName = keyof typeof WEB_COMPONENT_REGISTRY;

/**
 * JSX Registry - automatically derived from WEB_COMPONENT_REGISTRY
 * Maps web component tag names to their kebab-cased prop types
 * This is used in web-components.d.ts to provide JSX typing
 */
type WebComponentElementProps<Definition> = Definition extends {
  schema: infer Schema extends z.ZodObject;
}
  ? z.input<Schema>
  : Definition extends WebComponentDefinition<infer _S, infer P>
    ? P
    : never;

export type WebComponentJSXRegistry = {
  [K in keyof typeof WEB_COMPONENT_REGISTRY]: KebabCasedProperties<
    WebComponentElementProps<(typeof WEB_COMPONENT_REGISTRY)[K]> & {
      slot?: string;
      children?: ComponentChildren;
    }
  >;
};
