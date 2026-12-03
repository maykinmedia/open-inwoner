import { render } from '@testing-library/preact';
import { describe, it, expect, afterEach, beforeAll } from 'vitest';
import { FormFieldLabel, FORMFIELDLABEL_DEFINITION } from '.';
import { WebComponentLoader } from '@react/lib/web-component';

describe('FormFieldLabel', () => {
  describe('constants', () => {
    it('has the expected definition', () => {
      expect(FORMFIELDLABEL_DEFINITION.tagName).toBe('oip-form-field-label');
      expect(FORMFIELDLABEL_DEFINITION.options?.shadow).toBe(false);
    });
  });

  describe('Preact component', () => {
    it('renders a label element without crashing', () => {
      expect(() =>
        render(<FormFieldLabel>Vraag of opmerking</FormFieldLabel>)
      ).not.toThrow();
    });

    it('renders a label with the class and text', () => {
      const { container } = render(
        <FormFieldLabel>Vraag of opmerking</FormFieldLabel>
      );
      const label = container.querySelector('label');

      expect(label).toBeInTheDocument();
      expect(label).toHaveClass('utrecht-form-label');
      expect(label).toHaveTextContent('Vraag of opmerking');
    });
  });

  describe('Web Component', () => {
    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(
        FORMFIELDLABEL_DEFINITION.tagName
      );
    });

    afterEach(() => {
      document.body.innerHTML = '';
    });

    it('registers the oip-form-field-label custom element', () => {
      expect(customElements.get('oip-form-field-label')).toBeDefined();
    });
  });
});
