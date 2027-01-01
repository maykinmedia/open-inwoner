import { render } from '@testing-library/preact';
import { describe, expect, it, beforeAll, afterEach } from 'vitest';
import { Heading, HEADING_DEFINITION } from '.';
import { WebComponentLoader } from '@react/lib/web-component';

describe('Heading', () => {
  describe('constants', () => {
    it('has the expected definition', () => {
      expect(HEADING_DEFINITION.tagName).toBe('nl-heading');
      expect(HEADING_DEFINITION.options?.shadow).toBe(true);
    });
  });

  describe('Preact component', () => {
    it('renders a heading element without crashing', () => {
      expect(() => render(<Heading level={1}>Heading</Heading>)).not.toThrow();
    });
  });

  describe('Web Component', () => {
    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(HEADING_DEFINITION.tagName);
    });

    afterEach(() => {
      document.body.innerHTML = '';
    });

    it('renders heading into shadow DOM', () => {
      const element = document.createElement('nl-heading');
      element.setAttribute('level', '1');
      document.body.appendChild(element);
      expect(element.shadowRoot!.querySelector('h1')).toBeInTheDocument();
    });

    it('uses appearance for the style but keeps the semantic level', () => {
      const element = document.createElement('nl-heading');
      element.setAttribute('level', '3');
      element.setAttribute('appearance', 'level-2');
      document.body.appendChild(element);

      const heading = element.shadowRoot!.querySelector('h3');
      expect(heading).toBeInTheDocument();
      expect(heading).toHaveClass('nl-heading--level-2');
      expect(heading).not.toHaveClass('nl-heading--level-3');
    });
  });
});
