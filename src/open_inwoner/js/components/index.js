import * as htmxModule from 'htmx.org';
import 'htmx-ext-response-targets';

// Ensure we get the correct export
const htmx = htmxModule.default || htmxModule;

// Explicitly assign to window to ensure global availability
window.htmx = htmx;

// Configure HTMX
htmx.config.allowEval = false;
htmx.config.includeIndicatorStyles = false;

import './accessibility';
import './actions';
import './anchor-menu';
import { AnchorMobile } from './anchor-menu/anchor-menu-mobile';
import { CreateGumshoe } from './anchor-menu/anchor-menu';
import './autocomplete-search';
import './autocomplete';
import './autosumbit';
import { BfcacheReloader } from './bfcache-reload';
import './cases';
import './spinner';
import { DisableContactFormButton } from './form/DisableContactFormButton';
import { DisableSubmitButton } from './form/DisableSubmitButton';
import './confirmation';
import './contacts';
import { CookieBanner } from './cookie-consent';
import './datepicker';
import { Dropdown } from './dropdown';
import './emoji-button';
import './FilterBar';
import './form';
import './header';
import './map';
import './message-file';
import { Notification } from './notifications';
import './plans';
import './plan-preview';
import './questionnaire';
import './readmore';
import './search';
import { TabPanel } from './tab-panels';
import './toggle';
import { StatusAccordion } from './cases/status_accordion';
import './session';
import './siteimprove/error-tracking';
import './siteimprove/tracking';
import './twofactor-sms';
import { FileInput } from './form/FileInput';
import { AdditionInput } from './form/AdditionInput';
import { ToggleHide } from './card/ToggleHide';
import { StartConversation } from './start-conversation';

// eval() is problematic with CSP
htmx.config.allowEval = false;

// injecting a style element is problematic with CSP
htmx.config.includeIndicatorStyles = false;

// define selectors and callables to apply after we loaded a html fragment
const elementWrappers = [
  [CookieBanner.selector, (elt) => new CookieBanner(elt)],
  [Dropdown.selector, (elt) => new Dropdown(elt)],
  [CreateGumshoe.selector, (elt) => new CreateGumshoe(elt)],
  [DisableSubmitButton.selector, (elt) => new DisableSubmitButton(elt)],
  [
    DisableContactFormButton.selector,
    (elt) => new DisableContactFormButton(elt),
  ],
  [Notification.selector, (elt) => new Notification(elt)],
  [AnchorMobile.selector, (elt) => new AnchorMobile(elt)],
  [StatusAccordion.selector, (elt) => new StatusAccordion(elt)],
  [FileInput.selector, (elt) => new FileInput(elt)],
  [AdditionInput.selector, (elt) => new AdditionInput(elt)],
  [ToggleHide.selector, (elt) => new ToggleHide(elt)],
  [TabPanel.selector, (elt) => new TabPanel(elt)],
  [StartConversation.selector, (elt) => new StartConversation(elt)],
  // add more when needed
];

// harden against multiple events
// should not be needed but protects against unforeseen issues
let activeElements = [];

function wrapComponentsOf(targetElement) {
  console.debug(['wrapComponentsOf', targetElement]);
  // Only skip if it's a full page load (not an HTMX request)
  if (
    targetElement === document.body &&
    !document.body.hasAttribute('hx-boosted')
  ) {
    // htmx:load also triggers for regular window onload (although the language in the document doesn't mention it)
    // so components get multiple initialisations if they also self-initialize in their own file, and
    // this is not caught by the activeElements check because the initial initialisation is not visible here
    // taiga #1511 and #1544 should clean this up
    return;
  }
  // apply the javascript component wrappers
  for (const [selector, callable] of elementWrappers) {
    for (const elt of htmx.findAll(targetElement, selector)) {
      if (activeElements.indexOf(elt) < 0) {
        callable(elt);
        activeElements.push(elt);
        console.log(['htmx re-activated component on: ' + selector, elt]);
      } else {
        console.debug([
          'htmx skipped duplicate re-activation of component: ' + selector,
          elt,
        ]);
      }
    }
  }
  // clean-up removed elements
  activeElements = activeElements.filter((elt) => elt.isConnected);
}

htmx.onLoad(wrapComponentsOf);

new BfcacheReloader();

if (typeof htmx.on !== 'function') {
  console.error('HTMX not properly initialized at start!');
}
