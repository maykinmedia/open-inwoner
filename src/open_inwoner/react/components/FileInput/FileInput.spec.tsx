import { render } from '@testing-library/preact';
import { describe, it, expect, afterEach, beforeAll } from 'vitest';
import FileInput from './FileInput';
import { FILE_INPUT_DEFINITION } from '.';
import { WebComponentLoader } from '@react/lib/web-component';

describe('FileInput', () => {
  describe('constants', () => {
    it('has the expected definition', () => {
      expect(FILE_INPUT_DEFINITION.tagName).toBe('oip-file-input');
      expect(FILE_INPUT_DEFINITION.options?.shadow).toBe(false);
    });
  });

  it('renders a file input with the given name', () => {
    const { container } = render(<FileInput name="document" />);
    const input = container.querySelector('input') as HTMLInputElement;

    expect(input).not.toBeNull();
    expect(input.type).toBe('file');
    expect(input.name).toBe('document');
  });

  it('sets the id', () => {
    const { container } = render(<FileInput id="upload" />);
    const input = container.querySelector('input') as HTMLInputElement;

    expect(input.id).toBe('upload');
  });

  it('sets the accepted file types', () => {
    const { container } = render(<FileInput accept=".pdf,.jpg" />);
    const input = container.querySelector('input') as HTMLInputElement;

    expect(input.accept).toBe('.pdf,.jpg');
  });

  it('allows multiple files when multiple is true', () => {
    const { container } = render(<FileInput multiple />);
    const input = container.querySelector('input') as HTMLInputElement;

    expect(input.multiple).toBe(true);
  });

  it('is required when required is true', () => {
    const { container } = render(<FileInput required />);
    const input = container.querySelector('input') as HTMLInputElement;

    expect(input.required).toBe(true);
  });

  it('sets aria-invalid when invalid is true', () => {
    const { container } = render(<FileInput invalid />);
    const input = container.querySelector('input') as HTMLInputElement;

    expect(input.getAttribute('aria-invalid')).toBe('true');
  });

  it('does not set aria-invalid by default', () => {
    const { container } = render(<FileInput />);
    const input = container.querySelector('input') as HTMLInputElement;

    expect(input.getAttribute('aria-invalid')).toBeNull();
  });

  it('is disabled when disabled is true', () => {
    const { container } = render(<FileInput disabled />);
    const input = container.querySelector('input') as HTMLInputElement;

    expect(input.disabled).toBe(true);
  });

  describe('Web Component', () => {
    it('defines the supported props', () => {
      expect(FILE_INPUT_DEFINITION.propNames).toEqual([
        'name',
        'accept',
        'multiple',
        'required',
        'disabled',
      ]);
    });

    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(
        FILE_INPUT_DEFINITION.tagName
      );
    });

    afterEach(() => {
      document.body.innerHTML = '';
    });

    it('registers the oip-file-input custom element', () => {
      expect(customElements.get('oip-file-input')).toBeDefined();
    });
  });
});
