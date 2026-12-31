import { describe, expect, it } from 'vitest';
import { MenuItemsSchema, SideNavPropsSchema } from './schema';

const MENU_ITEM = {
  href: '/zaken',
  label: 'Zaken',
  icon: 'inbox',
  current: true,
  counter: 3,
};

const LOOKUP = {
  // Django changed or dropped a key, or sent the wrong type
  invalid: [
    { href: undefined },
    { label: undefined },
    { icon: 0 },
    { current: 'true' },
    { counter: '3' },
  ],
} as const;

describe('test SideNav zod schema', () => {
  describe('MenuItemsSchema', () => {
    it('accepts the menu items data Django renders', () => {
      expect(MenuItemsSchema.parse([MENU_ITEM])).toEqual([MENU_ITEM]);
    });

    it('accepts multiple lists of menu items', () => {
      expect(MenuItemsSchema.parse([[MENU_ITEM], [MENU_ITEM]])).toEqual([
        [MENU_ITEM],
        [MENU_ITEM],
      ]);
    });

    it('rejects an invalid item in the second list', () => {
      const items = [[MENU_ITEM], [{ ...MENU_ITEM, label: 0 }]];
      expect(MenuItemsSchema.safeParse(items).success).toBe(false);
    });

    it('accepts an item with only the required props', () => {
      const { href, label } = MENU_ITEM;
      expect(MenuItemsSchema.safeParse([{ href, label }]).success).toBe(true);
    });

    it('rejects invalid menu items', () => {
      LOOKUP.invalid.forEach((change) => {
        expect(
          MenuItemsSchema.safeParse([{ ...MENU_ITEM, ...change }]).success,
          JSON.stringify(change)
        ).toBe(false);
      });
    });
  });

  describe('SideNavPropsSchema', () => {
    it('accepts only an items id', () => {
      expect(
        SideNavPropsSchema.safeParse({ itemsId: 'menu-items' }).success
      ).toBe(true);
    });

    it('accepts the items as props', () => {
      expect(SideNavPropsSchema.safeParse({ items: [MENU_ITEM] }).success).toBe(
        true
      );
    });

    it('rejects an items id that is not a string', () => {
      expect(SideNavPropsSchema.safeParse({ itemsId: 0 }).success).toBe(false);
    });

    it('rejects props without an items id or items', () => {
      expect(SideNavPropsSchema.safeParse({}).success).toBe(false);
    });
  });
});
