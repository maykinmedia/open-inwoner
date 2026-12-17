export class StartConversation {
  static selector = '[data-start-conversation-toggle]';

  constructor(node) {
    this.node = node;
    this.section = this.node.closest('[data-conversation]');
    this.panel = this.section?.querySelector('[data-start-conversation-panel]');

    this.node.addEventListener('click', this.open.bind(this));
  }

  open(event) {
    event.preventDefault();
    if (!this.panel) return;

    this.panel.hidden = false;
    this.node.hidden = true;

    this.panel.querySelector('oip-select select')?.focus();
  }
}

/**
 * Controls the opening of the start conversation form
 */
const startConversationToggles = document.querySelectorAll(
  StartConversation.selector
);
[...startConversationToggles].forEach(
  (toggle) => new StartConversation(toggle)
);
