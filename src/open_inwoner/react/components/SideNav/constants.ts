import { WebComponentDefinition } from '@react/lib/web-component';
import type { SideNavProps } from './SideNav';

export const WEB_COMPONENT_NAME = 'oip-side-navigation' as const;

export const SIDE_NAV_DEFINITION: WebComponentDefinition<
  'oip-side-navigation',
  SideNavProps
> = {
  tagName: 'oip-side-navigation',
  propNames: ['items', 'itemsId'],
  options: { shadow: false },
  importer: () => import('./SideNav'),
};
