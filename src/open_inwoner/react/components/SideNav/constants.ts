import type { z } from '@react/lib/zod/zod';
import { defineWebComponent } from '@react/lib/web-component/define';
import { MenuItemSchema, SideNavPropsSchema } from './schema';

export type MenuItem = z.output<typeof MenuItemSchema>;

export type ISideNavProps = z.input<typeof SideNavPropsSchema>;
export type SideNavComponentProps = z.output<typeof SideNavPropsSchema>;

export const SIDE_NAV_DEFINITION = defineWebComponent({
  tagName: 'oip-side-navigation',
  schema: SideNavPropsSchema,
  options: { shadow: false },
  importer: () => import('./SideNav'),
});
