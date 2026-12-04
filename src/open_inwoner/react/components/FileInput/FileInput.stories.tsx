import { withLoader } from '@react/lib/decorators/storybook';
import { Meta, StoryObj } from '@storybook/preact-vite';
import { FILE_INPUT_DEFINITION } from '.';
import FileInput from './FileInput';

const meta: Meta<typeof FileInput> = {
  title: 'Components/FileInput',
  component: FileInput,
  args: {
    id: 'file-input',
    name: 'file-input-default',
    accept: '',
    multiple: false,
    required: false,
    disabled: false,
    invalid: false,
  },
  parameters: {
    layout: 'padded',
    docs: {
      description: {
        component: `
FileInput is a Preact component that lets the user upload one or more files from their device, using the Amsterdam design system.

**Features:**
- Built on @amsterdam/design-system-react
- Native file input with browser validation
- Supports required, disabled and multiple files

**Props:**
- \`id\`: ID of the input, used to connect a label.
- \`name\`: Name of the input, used when submitting a form.
- \`accept\`: Allowed file types, for example \`.pdf\` or \`image/*\` (optional).
- \`multiple\`: Allows selecting more than one file (default: false).
- \`required\`: Makes the input required (default: false).
- \`disabled\`: Disables the input (default: false).
- \`invalid\`: Marks the input as invalid with an \`aria-invalid\` (default: false).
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
    name: 'file-input-default',
  },
};

export const Accept: Story = {
  args: {
    name: 'file-input-accept',
    accept: '.pdf,.jpg,.png',
  },
};

export const Multiple: Story = {
  args: {
    name: 'file-input-multiple',
    multiple: true,
  },
};

export const Required: Story = {
  args: {
    name: 'file-input-required',
    required: true,
  },
};

export const Disabled: Story = {
  args: {
    name: 'file-input-disabled',
    disabled: true,
  },
};

export const Error: Story = {
  args: {
    name: 'file-input-error',
    invalid: true,
  },
};

export const AsWebComponent: Story = {
  decorators: [withLoader(FILE_INPUT_DEFINITION.tagName)],
  render: () => <oip-file-input name="file-input-webcomponent" />,
};
