import { withLoader } from '@react/lib/decorators/storybook';
import { Meta, StoryObj } from '@storybook/preact-vite';
import { CHATDIALOG_DEFINITION } from '.';
import ChatDialog from './ChatDialog';
import { MOCK_GESPREK, MOCK_GESPREK_EMPTY } from './mocks';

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

**Props:**
- \`gesprek\`: GesprekWeergave as object.
- \`jsonScriptId\`: Id of a \`<script type="application/json">\` made by Django's \`json_script\` (\`gesprek-data\`).
- \`headingLevel\`: Heading level of the title (optional, default 2).
        `,
      },
    },
  },
};
export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {
  name: 'Default',
  args: {
    gesprek: MOCK_GESPREK,
  },
};

export const Empty: Story = {
  name: 'Without bijdragen',
  args: {
    gesprek: MOCK_GESPREK_EMPTY,
  },
};

export const AsWebComponent: Story = {
  args: { jsonScriptId: 'ChatDialog-test-data' },
  decorators: [withLoader(CHATDIALOG_DEFINITION.tagName)],
  render: ({ jsonScriptId }) => (
    <>
      <script type="application/json" id={jsonScriptId}>
        {JSON.stringify(MOCK_GESPREK)}
      </script>
      <oip-chat-dialog json-script-id={jsonScriptId} />
    </>
  ),
};
