import { withLoader } from '@react/lib/decorators/storybook';
import { Meta, StoryObj } from '@storybook/preact-vite';
import { Select, SELECT_DEFINITION } from '.';

const meta: Meta<typeof Select> = {
  title: 'Components/Select',
  component: Select,
  args: {
    name: 'select-default',
    required: false,
    disabled: false,
  },
  parameters: {
    layout: 'padded',
    docs: {
      description: {
        component: `
Select is a Preact component that renders a dropdown list of options using the Utrecht component library. It accepts an array of options and displays them as a native select element.

**Features:**
- Built on @utrecht/component-library-react
- Options can be passed as props or loaded from a JSON script tag
- Custom dropdown arrow (Material icon expand_more)
- Supports required and disabled states

**Props:**
- \`options\`: Array of SelectOptionItem objects with value and label.
  - \`value\`: The value submitted with the form.
  - \`label\`: The text.
- \`optionsId\`: ID of a JSON script tag containing the options (for web component usage).
- \`name\`: Name of the select, used when submitting a form.
- \`required\`: Makes the select required (default: false).
- \`disabled\`: Disables the select (default: false).
- \`className\`: Extra CSS class, added next to \`oip-select\`.
      `,
      },
    },
  },
};
export default meta;

type Story = StoryObj<typeof meta>;

const MOCK_SELECT_OPTIONS = [
  { value: '1', label: 'Optie 1' },
  { value: '2', label: 'Optie 2' },
  { value: '3', label: 'Optie 3' },
  { value: '4', label: 'Optie 4' },
];

export const Default: Story = {
  name: 'Default',
  args: {
    name: 'select-default',
    options: MOCK_SELECT_OPTIONS,
  },
};

export const Required: Story = {
  name: 'Required',
  args: {
    name: 'select-required',
    options: MOCK_SELECT_OPTIONS,
    required: true,
  },
};

export const Disabled: Story = {
  name: 'Disabled',
  args: {
    name: 'select-disabled',
    options: MOCK_SELECT_OPTIONS,
    disabled: true,
  },
};

export const AsWebComponent: Story = {
  args: {},
  decorators: [withLoader(SELECT_DEFINITION.tagName)],
  render: () => (
    <>
      <script type="application/json" id="select-options">
        {JSON.stringify(MOCK_SELECT_OPTIONS)}
      </script>
      <oip-select name="select-webcomponent" options-id="select-options" />
    </>
  ),
};
