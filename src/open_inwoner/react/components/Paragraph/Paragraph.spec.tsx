import { render } from '@testing-library/preact';
import { describe, expect, it, beforeAll, afterEach } from 'vitest';
import { Paragraph, PARAGRAPH_DEFINITION, ParagraphPropsSchema } from '.';
import { WebComponentLoader } from '@react/lib/web-component';

describe('Paragraph', () => {
  describe('constants', () => {
    it('has the expected definition', () => {
      expect(PARAGRAPH_DEFINITION.tagName).toBe('nl-paragraph');
      expect(PARAGRAPH_DEFINITION.options?.shadow).toBe(true);
    });

    it('derives the prop names from the schema', () => {
      expect(PARAGRAPH_DEFINITION.schema).toBe(ParagraphPropsSchema);
      expect(PARAGRAPH_DEFINITION.propNames).toEqual(['purpose', 'className']);
    });
  });

  describe('schema', () => {
    it('accepts valid props', () => {
      expect(
        ParagraphPropsSchema.safeParse({
          purpose: 'lead',
          className: 'nl-paragraph--oip-muted',
        }).success
      ).toBe(true);
      expect(ParagraphPropsSchema.safeParse({}).success).toBe(true);
    });

    it('rejects an unknown purpose', () => {
      expect(ParagraphPropsSchema.safeParse({ purpose: 'intro' }).success).toBe(
        false
      );
    });
  });

  describe('Preact component', () => {
    it('renders a paragraph element without crashing', () => {
      expect(() => render(<Paragraph />)).not.toThrow();
    });
  });

  describe('Web Component', () => {
    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(PARAGRAPH_DEFINITION.tagName);
    });

    afterEach(() => {
      document.body.innerHTML = '';
    });

    it('renders paragraph into shadow DOM', () => {
      const element = document.createElement('nl-paragraph');
      document.body.appendChild(element);
      expect(element.shadowRoot!.querySelector('p')).toBeInTheDocument();
    });
  });
});
