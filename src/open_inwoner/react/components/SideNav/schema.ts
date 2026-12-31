import { z } from '@react/lib/zod/zod';
import { jsonScriptProps } from '@react/lib/zod/schemas';

export const MenuItemSchema = z.object({
  href: z.string(),
  label: z.string(),
  icon: z.string().optional(),
  current: z.boolean().optional(),
  counter: z.number().optional(),
});

export const MenuItemsSchema = z.union([
  z.array(MenuItemSchema),
  z.array(z.array(MenuItemSchema)),
]);

export const SideNavPropsSchema = jsonScriptProps(
  z.object({ items: MenuItemsSchema }),
  'itemsId'
);
