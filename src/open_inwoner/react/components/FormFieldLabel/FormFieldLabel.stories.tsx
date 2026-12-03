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
FormFieldLabel is a web component (\`<oip-form-field-label>\`) that renders a form label using the Utrecht component library. It labels a form field, such as a text input.

**Features:**
- Consistent label styling via Utrecht design tokens
- Rendered without shadow DOM, so the label can be linked to an input elsewhere on the page

**Usage:**
\`\`\`html
<oip-form-field-label>Vraag of opmerking</oip-form-field-label>
\`\`\`
        `,
      },
    },
  },
  args: {
    children: 'Vraag of opmerking',
  },
};

export default meta;

type Story = StoryObj<IFormFieldLabelProps>;

export const Default: Story = {};

export const AsWebComponent: Story = {
  render: ({ children }) => (
    <oip-form-field-label>{children}</oip-form-field-label>
  ),
};
