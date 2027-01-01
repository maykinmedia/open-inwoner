import { render, screen } from '@testing-library/preact';
import { describe, it, expect } from 'vitest';
import { HomePluginSection } from '.';

const INDICATOR_SELECTOR = '.plugin__notification-indicator';

describe('HomePluginSection', () => {
  it('renders without crashing', () => {
    render(<HomePluginSection title="TEST" columns={2} />);
    expect(screen.getByText('TEST')).toBeInTheDocument();
  });

  // Web component attributes are passed as strings
  it.each([undefined, false, 'false'] as const)(
    'hides the indicator when showIndicator is %j',
    (showIndicator) => {
      const { container } = render(
        <HomePluginSection
          title="TEST"
          columns={2}
          showIndicator={showIndicator}
        />
      );
      expect(container.querySelector(INDICATOR_SELECTOR)).toBeNull();
      expect(screen.getByText('TEST')).not.toHaveClass('indicator');
    }
  );

  it.each([true, 'true'] as const)(
    'shows the indicator when showIndicator is %j',
    (showIndicator) => {
      const { container } = render(
        <HomePluginSection
          title="TEST"
          columns={2}
          showIndicator={showIndicator}
        />
      );
      expect(container.querySelector(INDICATOR_SELECTOR)).toBeInTheDocument();
      expect(screen.getByText('TEST')).toHaveClass('indicator');
    }
  );
});
