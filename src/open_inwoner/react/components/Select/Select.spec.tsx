import { render } from '@testing-library/preact';
import { describe, it, expect, afterEach, beforeAll } from 'vitest';
import Select, { type SelectOptionItem } from './Select';
import { SELECT_DEFINITION } from '.';
import { WebComponentLoader } from '@react/lib/web-component';

const MOCK_OPTIONS: SelectOptionItem[] = [
  { value: '1', label: 'Optie 1' },
  { value: '2', label: 'Optie 2' },
  { value: '3', label: 'Optie 3' },
  { value: '4', label: 'Optie 4' },
];

describe('Select', () => {
  describe('constants', () => {
    it('has the expected definition', () => {
      expect(SELECT_DEFINITION.tagName).toBe('oip-select');
      expect(SELECT_DEFINITION.options?.shadow).toBe(false);
    });
  });

  it('renders a select with all options', () => {
    const { container } = render(
      <Select name="test-select" options={MOCK_OPTIONS} />
    );

    const select = container.querySelector('select');
    const options = container.querySelectorAll('option');

    expect(select).not.toBeNull();
    expect(options).toHaveLength(4);
    expect(options[0].textContent).toBe('Optie 1');
    expect(options[0].getAttribute('value')).toBe('1');
  });

  it('renders nothing when there are no options', () => {
    const { container } = render(<Select options={[]} />);

    expect(container.querySelector('select')).toBeNull();
  });

  it('sets the name attribute', () => {
    const { container } = render(
      <Select name="gemeente" options={MOCK_OPTIONS} />
    );
    const select = container.querySelector('select') as HTMLSelectElement;

    expect(select.getAttribute('name')).toBe('gemeente');
  });

  it('is required when required is true', () => {
    const { container } = render(
      <Select options={MOCK_OPTIONS} required noscript />
    );
    const select = container.querySelector('select') as HTMLSelectElement;

    expect(select.required).toBe(true);
  });

  it('is required when required is true', () => {
    const { container } = render(<Select options={MOCK_OPTIONS} required />);
    const select = container.querySelector('select') as HTMLSelectElement;

    expect(select.getAttribute('aria-required')).toBe('true');
  });

  it('is not required by default', () => {
    const { container } = render(<Select options={MOCK_OPTIONS} />);
    const select = container.querySelector('select') as HTMLSelectElement;

    expect(select.getAttribute('aria-required')).toBeNull();
  });

  it('is disabled when disabled is true', () => {
    const { container } = render(<Select options={MOCK_OPTIONS} disabled />);
    const select = container.querySelector('select') as HTMLSelectElement;

    expect(select.disabled).toBe(true);
  });

  describe('Web Component', () => {
    it('defines options and optionsId as supported props', () => {
      expect(SELECT_DEFINITION.propNames).toEqual([
        'options',
        'optionsId',
        'name',
        'disabled',
        'required',
      ]);
    });

    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(SELECT_DEFINITION.tagName);
    });

    afterEach(() => {
      document.body.innerHTML = '';
    });

    it('registers the oip-select custom element', () => {
      expect(customElements.get('oip-select')).toBeDefined();
    });
  });
});
