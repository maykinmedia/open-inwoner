import type { z } from '@react/lib/zod/zod';
import { defineWebComponent } from '@react/lib/web-component/define';
import { HomePluginCardPropsSchema } from './schema';

export type IHomePluginCardProps = z.input<typeof HomePluginCardPropsSchema>;
export type HomePluginCardComponentProps = z.output<
  typeof HomePluginCardPropsSchema
>;

export const HOME_PLUGIN_CARD_ITEM_DEFINITION = defineWebComponent({
  tagName: 'oip-home-plugin-card',
  schema: HomePluginCardPropsSchema,
  options: { shadow: false, i18n: false },
  importer: () => import('./HomePluginCard'),
});
