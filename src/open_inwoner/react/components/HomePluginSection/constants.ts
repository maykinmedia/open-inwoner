import type { ComponentChildren } from 'preact';
import type { z } from '@react/lib/zod/zod';
import { defineWebComponent } from '@react/lib/web-component/define';
import { HomePluginSectionPropsSchema } from './schema';

export type IHomePluginSectionProps = z.input<
  typeof HomePluginSectionPropsSchema
>;

export type HomePluginSectionComponentProps = z.output<
  typeof HomePluginSectionPropsSchema
> & { children?: ComponentChildren };

export const HOME_PLUGIN_SECTION_DEFINITION = defineWebComponent({
  tagName: 'oip-home-plugin-section',
  schema: HomePluginSectionPropsSchema,
  options: { shadow: false, i18n: false },
  importer: () => import('./HomePluginSection'),
});
