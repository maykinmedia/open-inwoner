import {
  SideNavigation,
  SideNavigationProps,
} from '@gemeente-denhaag/side-navigation';
import { MaterialIcon } from '@react/components/MaterialIcon';
import { usePropsOrScriptData } from '@react/lib/json';
import { AnyComponent as AC } from 'preact';
import type { MenuItem, SideNavComponentProps } from './constants';
import { MenuItemsSchema } from './schema';
import './SideNav.scss';

const SideNav: AC<SideNavComponentProps> = ({ items, itemsId }) => {
  if (!items && !itemsId) return <></>;

  // Get data from props or script tag
  const rawData = usePropsOrScriptData(items, itemsId, {
    schema: MenuItemsSchema,
    componentName: 'oip-side-navigation',
  });
  if (!rawData) return <></>;

  // Normalize to MenuItem[][] - check if first element is an array
  const normalized =
    rawData.length > 0 && Array.isArray(rawData[0])
      ? (rawData as MenuItem[][])
      : [rawData as MenuItem[]];

  // Transform menu data to DenHaag format
  const navigationItems = normalized.map((item) =>
    item?.map(({ icon, ...item }) => {
      // Make sure icon names are valid.
      icon = icon === 'euro_outline' ? 'euro' : icon;

      return {
        ...item,
        // Only include icon if it exists and is not empty
        icon: icon && icon.trim() ? <MaterialIcon name={icon} /> : undefined,
      };
    })
  ) satisfies SideNavigationProps['items'];

  return <SideNavigation items={navigationItems} />;
};

export default SideNav;
