import { withLoader } from '@react/lib/decorators/storybook';
import { Meta, StoryObj } from '@storybook/preact-vite';
import { CHATDIALOG_DEFINITION } from '.';
import ChatDialog from './ChatDialog';
import { MOCK_GESPREK, MOCK_GESPREK_CLOSED, MOCK_GESPREK_EMPTY } from './mocks';

const meta: Meta<typeof ChatDialog> = {
  title: 'Components/ChatDialog',
  component: ChatDialog,
  parameters: {
    layout: 'padded',
    docs: {
      description: {
        component: `
ChatDialog renders a conversation (gesprek) about a zaak, using \`@mijnservices/chat-dialog\`. It reads a \`GesprekWeergave\` from the backend and maps every bijdrage to a ChatMessage.

**Features:**
- Title, start date and case number
- Messages from the resident (right) and the organization (left)
- Attachments with file type, size and download link
- Reply form with htmx (only when the gesprek is open)

**Props:**
- \`gesprek\`: GesprekWeergave as object.
- \`jsonScriptId\`: Id of a \`<script type="application/json">\` made by Django's \`json_script\` (\`gesprek-data\`).
- \`headingLevel\`: Heading level of the title (optional, default 2).
- \`formAction\`: URL for hx-post. Without it the dialog is read-only.
- \`formTarget\`: hx-target for the response (optional, default \`#gesprek-detail\`).
- \`csrfToken\`: Django CSRF token, sent as \`X-CSRFToken\` header.
- \`accept\`: Allowed file types, e.g. \`.pdf,.png\`.
- \`formError\`: Error from the Django form, after a failed post.
- \`formValue\`: Text the user typed, kept after a failed post.

**Note:** htmx is not loaded in Storybook, so sending the form here reloads the story.
        `,
      },
    },
  },
};
export default meta;

type Story = StoryObj<typeof meta>;

const MOCK_FORM_ARGS = {
  formAction: '/mijn-aanvragen/gesprekken/reply/',
  csrfToken: 'mock-csrf-token',
  accept: '.gif,.jpeg,.jpg,.pdf,.png',
};

export const Default: Story = {
  name: 'Default',
  args: {
    gesprek: MOCK_GESPREK,
  },
};

export const WithForm: Story = {
  name: 'With form',
  args: {
    gesprek: MOCK_GESPREK,
    ...MOCK_FORM_ARGS,
  },
};

export const WithFormError: Story = {
  name: 'With form error',
  args: {
    gesprek: MOCK_GESPREK,
    ...MOCK_FORM_ARGS,
    formError: 'Het bestand is te groot. De maximale grootte is 50 MB.',
    formValue: 'Hierbij de foto van mijn kapotte wasmachine.',
  },
};

export const Closed: Story = {
  name: 'Closed (no form)',
  args: {
    gesprek: MOCK_GESPREK_CLOSED,
    ...MOCK_FORM_ARGS,
  },
};

export const Empty: Story = {
  name: 'Without bijdragen',
  args: {
    gesprek: MOCK_GESPREK_EMPTY,
  },
};

export const AsWebComponent: Story = {
  args: { jsonScriptId: 'ChatDialog-test-data', ...MOCK_FORM_ARGS },
  decorators: [withLoader(CHATDIALOG_DEFINITION.tagName)],
  render: ({ jsonScriptId, formAction, csrfToken, accept }) => (
    <>
      <script type="application/json" id={jsonScriptId}>
        {JSON.stringify(MOCK_GESPREK)}
      </script>
      <oip-chat-dialog
        json-script-id={jsonScriptId}
        form-action={formAction}
        csrf-token={csrfToken}
        accept={accept}
      />
    </>
  ),
};
