import { AnyComponent as AC } from 'preact';
import { MaterialIcon } from '../MaterialIcon';
import type { HomePluginSectionComponentProps } from './constants';
import './HomePluginSection.scss';

const HomePluginSection: AC<HomePluginSectionComponentProps> = ({
  title = '',
  nextUrl = '',
  nextUrlLabel = '',
  showIndicator = false,
  columns = 2,
  children,
}) => {
  return (
    <section class="plugin">
      <header class="plugin__header">
        {title && (
          <div class={showIndicator ? 'heading-2__indicator' : ''}>
            <h2 class={`utrecht-heading-2 ${showIndicator ? 'indicator' : ''}`}>
              {title}
            </h2>
            {showIndicator && (
              <MaterialIcon
                name="fiber_manual_record"
                outlined={false}
                extraClassName={['plugin__notification-indicator']}
              />
            )}
          </div>
        )}
        {nextUrl && (
          <a
            class="button button--textless button--icon button--icon-after"
            href={nextUrl}
            title={nextUrlLabel}
            aria-label={nextUrlLabel}
          >
            <MaterialIcon name="arrow_forward" outlined={false} />
            {nextUrlLabel}
          </a>
        )}
      </header>
      <div class="plugin__grid" style={`--plugin-columns: ${columns}`}>
        {children}
      </div>
    </section>
  );
};

export default HomePluginSection;
