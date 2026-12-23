import { render } from '@testing-library/preact';
import { afterEach, beforeAll, beforeEach, describe, expect, it } from 'vitest';
import {
  collectWebComponentPropsErrors,
  type WebComponentPropsErrors,
} from '@react/lib/testing';
import { WebComponentLoader } from '@react/lib/web-component';
import { Paragraph, PARAGRAPH_DEFINITION, ParagraphPropsSchema } from '.';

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

  describe('Preact component', () => {
    it('renders a paragraph element without crashing', () => {
      expect(() => render(<Paragraph />)).not.toThrow();
    });
  });

  describe('Web Component', () => {
    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(PARAGRAPH_DEFINITION.tagName);
    });

    let propsErrors: WebComponentPropsErrors;

    beforeEach(() => {
      propsErrors = collectWebComponentPropsErrors();
    });

    afterEach(() => {
      propsErrors.stop();
      document.body.innerHTML = '';
    });

    it('renders a plain paragraph without props', () => {
      const element = document.createElement('nl-paragraph');
      document.body.appendChild(element);

      const paragraph = element.shadowRoot!.querySelector('p');
      expect(paragraph).toHaveClass('nl-paragraph');
      expect(paragraph).not.toHaveClass('nl-paragraph--lead');
      expect(propsErrors.thrown).toEqual([]);
    });

    it('renders a lead paragraph with purpose="lead"', () => {
      // Set the attributes before adding the element: the component reads them
      // when it is connected, like it does for HTML rendered by Django.
      const element = document.createElement('nl-paragraph');
      element.setAttribute('purpose', 'lead');
      document.body.appendChild(element);

      expect(element.shadowRoot!.querySelector('p')).toHaveClass(
        'nl-paragraph--lead'
      );
      expect(propsErrors.thrown).toEqual([]);
    });

    it('adds the classes of class-name', () => {
      const element = document.createElement('nl-paragraph');
      element.setAttribute('class-name', 'nl-paragraph--oip-muted');
      document.body.appendChild(element);

      expect(element.shadowRoot!.querySelector('p')).toHaveClass(
        'nl-paragraph--oip-muted'
      );
      expect(propsErrors.thrown).toEqual([]);
    });

    it('throws for an invalid purpose', () => {
      const element = document.createElement('nl-paragraph');
      element.setAttribute('purpose', 'intro');
      document.body.appendChild(element);

      expect(propsErrors.thrown).toHaveLength(1);
      expect(propsErrors.thrown[0].componentName).toBe('nl-paragraph');
      expect(propsErrors.thrown[0].issues[0].path).toEqual(['purpose']);
    });
  });
});
