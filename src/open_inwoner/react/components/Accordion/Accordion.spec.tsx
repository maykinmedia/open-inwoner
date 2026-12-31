import { WebComponentLoader } from '@react/lib/web-component';
import { render } from '@testing-library/preact';
import { afterEach, beforeAll, beforeEach, describe, expect, it } from 'vitest';
import {
  collectWebComponentPropsErrors,
  type WebComponentPropsErrors,
} from '@react/lib/testing';
import {
  Accordion,
  ACCORDION_DEFINITION,
  AccordionPropsSchema,
  factoryAccordion,
} from '.';

describe('Accordion', () => {
  describe('initialOpen prop', () => {
    it('is closed by default', () => {
      const { container } = render(<Accordion {...factoryAccordion()} />);
      expect(container.querySelector('details')).not.toHaveAttribute('open');
    });

    it('is open when initialOpen is true', () => {
      const { container } = render(
        <Accordion {...factoryAccordion({ initialOpen: true })} />
      );
      expect(container.querySelector('details')).toHaveAttribute('open');
    });
  });

  describe('Web Component definition', () => {
    it('uses the correct tag name', () => {
      expect(ACCORDION_DEFINITION.tagName).toBe('oip-accordion');
    });

    it('derives the prop names from the schema', () => {
      expect(ACCORDION_DEFINITION.schema).toBe(AccordionPropsSchema);
      expect(ACCORDION_DEFINITION.propNames).toEqual(['initialOpen']);
    });

    it('uses shadow DOM', () => {
      expect(ACCORDION_DEFINITION.options?.shadow).toBe(true);
    });

    it('uses adoptedStyleSheets', () => {
      if (ACCORDION_DEFINITION.options?.shadow)
        expect(ACCORDION_DEFINITION.options.adoptedStyleSheets?.length).toBe(1);
    });
  });

  describe('Web Component', () => {
    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(ACCORDION_DEFINITION.tagName);
    });

    let propsErrors: WebComponentPropsErrors;

    beforeEach(() => {
      propsErrors = collectWebComponentPropsErrors();
    });

    afterEach(() => {
      propsErrors.stop();
      document.body.innerHTML = '';
    });

    it('registers the oip-accordion custom element', () => {
      expect(customElements.get(ACCORDION_DEFINITION.tagName)).toBeDefined();
    });

    it('is open with initial-open="true"', () => {
      // Set the attributes before adding the element: the component reads them
      // when it is connected, like it does for HTML rendered by Django.
      const accordion = document.createElement(ACCORDION_DEFINITION.tagName);
      accordion.setAttribute('initial-open', 'true');
      document.body.appendChild(accordion);

      expect(accordion.shadowRoot!.querySelector('details')).toHaveAttribute(
        'open'
      );
      expect(propsErrors.thrown).toEqual([]);
    });

    it('is closed with initial-open="false"', () => {
      // A non-empty string is truthy: without parsing this would be open.
      const accordion = document.createElement(ACCORDION_DEFINITION.tagName);
      accordion.setAttribute('initial-open', 'false');
      document.body.appendChild(accordion);

      expect(
        accordion.shadowRoot!.querySelector('details')
      ).not.toHaveAttribute('open');
      expect(propsErrors.thrown).toEqual([]);
    });

    it('is closed without the attribute', () => {
      const accordion = document.createElement(ACCORDION_DEFINITION.tagName);
      document.body.appendChild(accordion);

      expect(
        accordion.shadowRoot!.querySelector('details')
      ).not.toHaveAttribute('open');
      expect(propsErrors.thrown).toEqual([]);
    });

    it('throws for an invalid initial-open value', () => {
      const accordion = document.createElement(ACCORDION_DEFINITION.tagName);
      accordion.setAttribute('initial-open', 'yes');
      document.body.appendChild(accordion);

      expect(propsErrors.thrown).toHaveLength(1);
      expect(propsErrors.thrown[0].componentName).toBe(
        ACCORDION_DEFINITION.tagName
      );
      expect(propsErrors.thrown[0].issues[0].path).toEqual(['initialOpen']);
    });
  });
});
