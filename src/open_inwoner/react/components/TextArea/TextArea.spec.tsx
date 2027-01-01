import { render } from '@testing-library/preact';
import { describe, it, expect, afterEach, beforeAll } from 'vitest';
import TextArea from './TextArea';
import { TEXTAREA_DEFINITION } from '.';
import { WebComponentLoader } from '@react/lib/web-component';

describe('TextArea', () => {
  describe('constants', () => {
    it('has the expected definition', () => {
      expect(TEXTAREA_DEFINITION.tagName).toBe('oip-textarea');
      expect(TEXTAREA_DEFINITION.options?.shadow).toBe(false);
    });
  });

  describe('Preact component', () => {
    it('renders a textarea with name, rows and maxLength', () => {
      const { container } = render(
        <TextArea id="question" name="question" rows={5} maxLength={250} />
      );
      const textarea = container.querySelector('textarea')!;
      expect(textarea).not.toBeNull();
      expect(textarea.getAttribute('name')).toBe('question');
      expect(textarea.getAttribute('rows')).toBe('5');
      expect(textarea.getAttribute('maxlength')).toBe('250');
    });

    it('renders a textarea with placeholder', () => {
      const { container } = render(<TextArea placeholder="text placeholder" />);
      const textarea = container.querySelector('textarea')!;
      expect(textarea.getAttribute('placeholder')).toBe('text placeholder');
    });

    it('renders a disabled textarea', () => {
      const { container } = render(<TextArea disabled />);
      const textarea = container.querySelector('textarea')!;
      expect(textarea.disabled).toBe(true);
    });

    it('renders a required textarea', () => {
      const { container } = render(<TextArea required />);
      const textarea = container.querySelector('textarea')!;
      expect(textarea.getAttribute('aria-required')).toBe('true');
    });

    it('renders an invalid textarea', () => {
      const { container } = render(<TextArea invalid />);
      const textarea = container.querySelector('textarea')!;
      expect(textarea.getAttribute('aria-invalid')).toBe('true');
    });

    it('renders a readonly textarea', () => {
      const { container } = render(<TextArea readOnly />);
      const textarea = container.querySelector('textarea')!;
      expect(textarea.readOnly).toBe(true);
    });

    it('turns spellcheck off', () => {
      const { container } = render(<TextArea spellcheck={false} />);
      const textarea = container.querySelector('textarea')!;
      expect(textarea.getAttribute('spellcheck')).toBe('false');
    });
  });

  describe('Web Component', () => {
    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(TEXTAREA_DEFINITION.tagName);
    });

    afterEach(() => {
      document.body.innerHTML = '';
    });

    it('renders a textarea from HTML attributes', () => {
      document.body.innerHTML = `<oip-textarea name="question" rows="5" max-length="250" placeholder="text placeholder"></oip-textarea>`;
      const textarea = document.querySelector('oip-textarea textarea');
      expect(textarea).not.toBeNull();
      expect(textarea!.getAttribute('name')).toBe('question');
      expect(textarea!.getAttribute('rows')).toBe('5');
      expect(textarea!.getAttribute('maxlength')).toBe('250');
      expect(textarea!.getAttribute('placeholder')).toBe('text placeholder');
    });
  });
});
