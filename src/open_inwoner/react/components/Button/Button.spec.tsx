import { render, fireEvent } from '@testing-library/preact';
import { describe, expect, it, beforeAll, afterEach, vi } from 'vitest';
import { Button, BUTTON_DEFINITION } from '.';
import { WebComponentLoader } from '@react/lib/web-component';

describe('Button', () => {
  describe('constants', () => {
    it('has the expected definition', () => {
      expect(BUTTON_DEFINITION.tagName).toBe('nl-button');
      expect(BUTTON_DEFINITION.options?.shadow).toBe(false);
    });
  });

  describe('Preact component', () => {
    it('renders a button with type button element without crashing', () => {
      expect(() =>
        render(<Button type="button">Opslaan</Button>)
      ).not.toThrow();
    });

    it('renders a button with type submit', () => {
      const { container } = render(<Button type="submit">Opslaan</Button>);
      const button = container.querySelector('button')!;
      expect(button.getAttribute('type')).toBe('submit');
    });

    it('calls handleClick when clicked', () => {
      const handleClick = vi.fn();
      const { container } = render(
        <Button handleClick={handleClick}>Opslaan</Button>
      );
      const button = container.querySelector('button')!;
      fireEvent.click(button);
      expect(handleClick).toHaveBeenCalledTimes(1);
    });

    it('does not call handleClick when disabled', () => {
      const handleClick = vi.fn();
      const { container } = render(
        <Button handleClick={handleClick} disabled>
          Opslaan
        </Button>
      );
      const button = container.querySelector('button')!;
      fireEvent.click(button);
      expect(handleClick).not.toHaveBeenCalled();
      expect(button.getAttribute('aria-disabled')).toBe('true');
    });

    it('uses the real disabled attribute when type is submit', () => {
      const { container } = render(
        <Button type="submit" disabled>
          Vraag versturen
        </Button>
      );
      const button = container.querySelector('button')!;
      expect(button.disabled).toBe(true);
      expect(button.getAttribute('type')).toBe('submit');
    });

    it('keeps the label for screen readers when iconOnly is set', () => {
      const { container } = render(
        <Button iconOnly iconStart="close">
          Sluiten
        </Button>
      );
      const button = container.querySelector('button')!;
      expect(button.classList.contains('nl-button--icon-only')).toBe(true);
      expect(button.textContent).toContain('Sluiten');
    });

    it('renders a string iconStart as a Material icon', () => {
      const { container } = render(<Button iconStart="search">Zoeken</Button>);
      const icon = container.querySelector('.nl-button__icon-start');
      expect(icon).not.toBeNull();
      expect(icon!.textContent).toContain('search');
    });

    it('renders a primary button', () => {
      const { container } = render(<Button purpose="primary">Opslaan</Button>);
      const button = container.querySelector('button')!;
      expect(button.classList.contains('nl-button--primary')).toBe(true);
    });

    it('renders a secondary button', () => {
      const { container } = render(
        <Button purpose="secondary">Opslaan</Button>
      );
      const button = container.querySelector('button')!;
      expect(button.classList.contains('nl-button--secondary')).toBe(true);
    });

    it('renders a subtle button', () => {
      const { container } = render(<Button purpose="subtle">Opslaan</Button>);
      const button = container.querySelector('button')!;
      expect(button.classList.contains('nl-button--subtle')).toBe(true);
    });

    it('renders a subtle negative button', () => {
      const { container } = render(
        <Button purpose="subtle" hint="negative">
          Profiel verwijderen
        </Button>
      );
      const button = container.querySelector('button')!;
      expect(button.classList.contains('nl-button--subtle')).toBe(true);
      expect(button.classList.contains('nl-button--negative')).toBe(true);
    });

    it('renders a string iconEnd as a Material icon', () => {
      const { container } = render(
        <Button iconEnd="arrow_forward">Volgende</Button>
      );
      const icon = container.querySelector('.nl-button__icon-end');
      expect(icon).not.toBeNull();
      expect(icon!.textContent).toContain('arrow_forward');
    });

    it('renders a disabled button', () => {
      const { container } = render(<Button disabled>Vraag versturen</Button>);
      const button = container.querySelector('button')!;
      expect(button.classList.contains('nl-button--disabled')).toBe(true);
    });

    it('renders a positive button', () => {
      const { container } = render(
        <Button purpose="primary" hint="positive">
          Opslaan
        </Button>
      );
      const button = container.querySelector('button')!;
      expect(button.classList.contains('nl-button--positive')).toBe(true);
    });

    it('renders a fullwidth button', () => {
      const { container } = render(<Button fullWidth>Opslaan</Button>);
      const button = container.querySelector('button')!;
      expect(button.classList.contains('nl-button--fullwidth')).toBe(true);
    });
  });

  describe('Web Component', () => {
    beforeAll(async () => {
      await WebComponentLoader.importWebComponent(BUTTON_DEFINITION.tagName);
    });

    afterEach(() => {
      document.body.innerHTML = '';
    });

    it('renders a button from HTML attributes', () => {
      document.body.innerHTML = `<nl-button label="Sluiten" purpose="subtle" icon-start="close" icon-only="true"></nl-button>`;
      const button = document.querySelector('nl-button button');
      expect(button).not.toBeNull();
      expect(button!.classList.contains('nl-button--subtle')).toBe(true);
      expect(button!.classList.contains('nl-button--icon-only')).toBe(true);
    });
  });
});
