import { withLoader } from '@react/lib/decorators';
import type { Meta, StoryObj } from '@storybook/preact-vite';
import FormFieldLabel from './FormFieldLabel';
import { FORMFIELDLABEL_DEFINITION, type IFormFieldLabelProps } from '.';

const meta: Meta<IFormFieldLabelProps> = {
  title: 'Components/FormFieldLabel',
  component: FormFieldLabel,
  decorators: [withLoader(FORMFIELDLABEL_DEFINITION.tagName)],
  parameters: {
    layout: 'padded',
    docs: {
      description: {
        component: `
FormFieldLabel is a web component (\`<oip-form-field-label>\`) that renders a form label using the Utrecht component library.

**Features:**
- Consistent label styling via Utrecht design tokens

**Props:**
- \`label\`: Text of the label. Can also be passed as children.

**Usage:**
\`\`\`html
<oip-form-field-label label="Vraag of opmerking"></oip-form-field-label>
\`\`\`
        `,
      },
    },
  },
  args: {
    label: 'Vraag of opmerking',
  },
  argTypes: {
    label: {
      description: 'Text of the label. Can also be passed as children.',
      control: 'text',
      table: { type: { summary: 'string' } },
    },
  },
};

export default meta;

type Story = StoryObj<IFormFieldLabelProps>;

export const Default: Story = {};

export const AsWebComponent: Story = {
  render: ({ label }) => <oip-form-field-label label={label} />,
};
