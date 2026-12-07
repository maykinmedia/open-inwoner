import { describe, expect, it, vi } from 'vitest';
import { render, screen, waitFor } from '@testing-library/preact';
import type { ComponentChildren } from 'preact';
import { useIntl } from 'react-intl';
import { z } from 'zod';
import {
  withIntl,
  withPropsValidation,
  IntlWrapperNL,
  IntlWrapperEN,
} from './web-component';
import { WebComponentPropsError } from '../web-component/webcomponent-property-parser';

const LocaleDisplay = () => {
  const { locale } = useIntl();
  return <div>{locale}</div>;
};

describe('web-component decorators', () => {
  describe('IntlWrapperNL', () => {
    it('provides nl locale', () => {
      render(
        <IntlWrapperNL>
          <LocaleDisplay />
        </IntlWrapperNL>
      );
      expect(screen.getByText('nl')).toBeInTheDocument();
    });
  });

  describe('IntlWrapperEN', () => {
    it('provides en locale', () => {
      render(
        <IntlWrapperEN>
          <LocaleDisplay />
        </IntlWrapperEN>
      );
      expect(screen.getByText('en')).toBeInTheDocument();
    });
  });

  describe('withIntl', () => {
    it('wraps component with I18nProvider', async () => {
      const TestComponent = () => <div>content</div>;
      const Wrapped = withIntl(TestComponent);
      render(<Wrapped />);
      await waitFor(() =>
        expect(screen.getByText('content')).toBeInTheDocument()
      );
    });

    it('passes props through to the wrapped component', async () => {
      const TestComponent = (props: { title: string }) => (
        <div>{props.title}</div>
      );
      const Wrapped = withIntl(TestComponent);
      render(<Wrapped title="hello" />);
      await waitFor(() =>
        expect(screen.getByText('hello')).toBeInTheDocument()
      );
    });
  });

  describe('withPropsValidation', () => {
    const schema = z.object({
      title: z.string().min(1),
      count: z.coerce.number().default(0),
    });

    type TestProps = z.input<typeof schema> & { children?: ComponentChildren };

    const TestComponent = ({ title, count, children }: TestProps) => (
      <div>
        {title}:{String(count)}:{typeof count}
        {children}
      </div>
    );

    it('passes parsed props (coerced, with defaults) to the component', () => {
      const Wrapped = withPropsValidation(TestComponent, schema, 'oip-test');
      render(<Wrapped title="hello" count="3" />);
      expect(screen.getByText('hello:3:number')).toBeInTheDocument();

      render(<Wrapped title="defaults" />);
      expect(screen.getByText('defaults:0:number')).toBeInTheDocument();
    });

    it('passes props outside the schema, like children, through', () => {
      const Wrapped = withPropsValidation(TestComponent, schema, 'oip-test');
      render(
        <Wrapped title="hello">
          <span>child</span>
        </Wrapped>
      );
      expect(screen.getByText('child')).toBeInTheDocument();
    });

    it('throws a WebComponentPropsError on invalid props in test mode', () => {
      vi.spyOn(console, 'error').mockImplementation(() => {});
      const Wrapped = withPropsValidation(TestComponent, schema, 'oip-test');
      expect(() => render(<Wrapped title="" />)).toThrow(
        WebComponentPropsError
      );
      vi.restoreAllMocks();
    });
  });
});
