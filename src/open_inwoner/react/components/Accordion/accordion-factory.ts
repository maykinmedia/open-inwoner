import type { AccordionComponentProps } from './constants';

export const factoryAccordion = (
  overrides: Partial<AccordionComponentProps> = {}
): AccordionComponentProps => ({ initialOpen: false, ...overrides });
