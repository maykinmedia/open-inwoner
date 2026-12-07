import { AnyComponent as AC } from 'preact';
import type { AccordionComponentProps } from './constants';
import './Accordion.scss';

/**
 * Accordion — a collapsible disclosure widget built on native `<details>`/`<summary>` elements.
 *
 * Designed as a web component (`<oip-accordion>`). Accepts content via named slots:
 * - `summary`: heading/title area
 * - `icon`: toggle icon (e.g. `<material-icon>`)
 * - default slot: disclosed content
 *
 * The defaults are in `AccordionPropsSchema`.
 */
const Accordion: AC<AccordionComponentProps> = ({ initialOpen }) => {
  return (
    <details class="accordion" open={initialOpen}>
      <summary class="accordion__summary">
        <slot name="summary" />
        <slot name="icon" class="accordion__icon" />
      </summary>
      <slot />
    </details>
  );
};

export default Accordion;
