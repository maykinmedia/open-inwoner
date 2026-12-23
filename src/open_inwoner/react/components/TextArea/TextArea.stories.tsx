import { withLoader } from '@react/lib/decorators/storybook';
import { Meta, StoryObj } from '@storybook/preact-vite';
import { TextArea, TEXTAREA_DEFINITION } from '.';

const meta: Meta<typeof TextArea> = {
  title: 'Components/TextArea',
  component: TextArea,
  args: {
    name: 'textarea-default',
    required: false,
    disabled: false,
  },
  parameters: {
    layout: 'padded',
    docs: {
      description: {
        component: `
Textarea is a Preact component that renders a multi-line text field using the Utrecht component library. Use it for longer text, such as a question or a comment.

**Features:**
- Built on @utrecht/component-library-react
- Styled with the \`--utrecht-textarea-*\` design tokens
- Supports required, disabled and invalid states
- Height set with \`rows\`, maximum length with \`maxLength\`

**Props:**
- \`id\`: ID of the textarea. Use the same value in the \`for\` of the label.
- \`name\`: Name of the textarea, used when submitting a form.
- \`rows\`: Number of visible lines of text (browser default: 2).
- \`maxLength\`: Maximum number of characters the user can type.
- \`placeholder\`: Example text shown when the textarea is empty.
- \`spellcheck\`: Turns the browser spell check on or off (default: browser default, usually on).
- \`required\`: Makes the textarea required (default: false).
- \`disabled\`: Disables the textarea (default: false).
- \`invalid\`: Shows the invalid state, for example after a validation error (default: false).
      `,
      },
    },
  },
};
export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {
  args: {
    id: 'default',
    name: 'default',
  },
  render: (args) => <TextArea {...args} />,
};

export const Disabled: Story = {
  args: {
    id: 'disabled',
    name: 'disabled',
    rows: 4,
    disabled: true,
  },
  render: (args) => <TextArea {...args} />,
};

export const invalid: Story = {
  args: {
    id: 'invalid',
    name: 'invalid',
    rows: 4,
    invalid: true,
  },
  render: (args) => <TextArea {...args} />,
};

export const SpellCheckOff: Story = {
  args: {
    id: 'spellcheck-off',
    name: 'spellchec-off',
    rows: 4,
    spellcheck: false,
  },
  render: (args) => <TextArea {...args} />,
};

export const maxLength: Story = {
  args: {
    id: 'maxlength',
    name: 'maxlength',
    rows: 4,
    maxLength: 2,
  },
  render: (args) => <TextArea {...args} />,
};

export const rows10: Story = {
  args: {
    id: 'rows-10',
    name: 'rows10',
    rows: 10,
  },
  render: (args) => <TextArea {...args} />,
};

export const placeholder: Story = {
  args: {
    id: 'placeholder',
    name: 'placeholder',
    rows: 4,
    placeholder: 'Typ hier uw vraag',
  },
  render: (args) => <TextArea {...args} />,
};

export const required: Story = {
  args: {
    id: 'required',
    name: 'required',
    rows: 4,
    required: true,
  },
  render: (args) => <TextArea {...args} />,
};

export const readOnly: Story = {
  args: {
    id: 'readonly',
    name: 'readonly',
    rows: 4,
    readonly: true,
  },
  render: (args) => <TextArea {...args} />,
};

export const AsWebComponent: Story = {
  decorators: [withLoader(TEXTAREA_DEFINITION.tagName)],
  render: () => (
    <oip-textarea
      id="webcomponent"
      name="webcomponent"
      rows="5"
      max-length="250"
    />
  ),
};
