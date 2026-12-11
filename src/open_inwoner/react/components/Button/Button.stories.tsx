import { withLoader } from '@react/lib/decorators/storybook';
import type { Meta, StoryObj } from '@storybook/preact-vite';
import { fn } from 'storybook/test';
import { BUTTON_DEFINITION } from '.';
import Button from './Button';
import MaterialIcon from '../MaterialIcon/MaterialIcon';

const meta: Meta<typeof Button> = {
  title: 'Components / Button',
  component: Button,
  args: {
    label: 'Opslaan',
    type: 'button',
    disabled: false,
    iconOnly: false,
    fullWidth: false,
    handleClick: fn(),
  },
  argTypes: {
    label: {
      description:
        'Text of the button. Stays available for screen readers when iconOnly is set.',
      control: 'text',
      table: { type: { summary: 'string' } },
    },
    purpose: {
      description:
        'Visual style of the button. Without purpose the default style is used.',
      control: 'radio',
      options: [undefined, 'primary', 'secondary', 'subtle'],
      table: {
        type: { summary: "'primary' | 'secondary' | 'subtle'" },
        defaultValue: { summary: 'undefined (default)' },
      },
    },
    hint: {
      description:
        'Positive or negative variant of the purpose. Only works together with a purpose.',
      control: 'radio',
      options: [undefined, 'positive', 'negative'],
      table: { type: { summary: "'positive' | 'negative'" } },
    },
    type: {
      description:
        'Button type. With submit, disabled uses the real disabled attribute.',
      control: 'radio',
      options: ['button', 'submit', 'reset'],
      table: {
        type: { summary: "'button' | 'submit' | 'reset'" },
        defaultValue: { summary: 'button' },
      },
    },
    disabled: {
      description:
        'Disables the button. Uses aria-disabled (stays focusable), or the real disabled attribute when type is submit.',
      control: 'boolean',
      table: {
        type: { summary: 'boolean' },
        defaultValue: { summary: 'false' },
      },
    },
    iconOnly: {
      description:
        'Shows only the icon. The label is visually hidden but still read by screen readers.',
      control: 'boolean',
      table: {
        type: { summary: 'boolean' },
        defaultValue: { summary: 'false' },
      },
    },
    fullWidth: {
      description: 'Takes the full width of its container.',
      control: 'boolean',
      table: {
        type: { summary: 'boolean' },
        defaultValue: { summary: 'false' },
      },
    },
    iconStart: { control: false },
    iconEnd: { control: false },
    handleClick: {
      description:
        'Called when the button is clicked. Not called when disabled.',
      table: { type: { summary: 'MouseEventHandler<HTMLButtonElement>' } },
    },
  },
  parameters: {
    layout: 'padded',
    docs: {
      description: {
        component: `
Button is a Preact component built on the NL Design System Button (@nl-design-system-candidate/button-react).

**Features:**
- Default, primary, secondary and subtle purpose
- Positive and negative hint
- Icon before or after the label, or icon-only
- Disabled state with \`aria-disabled\`, so the button stays focusable. With \`type="submit"\` the real \`disabled\` attribute is used.

**Props:**
- \`label\`: Text of the button. Can also be passed as children.
- \`purpose\`: \`primary\`, \`secondary\` or \`subtle\` (optional). Without purpose the default style is used.
- \`hint\`: \`positive\` or \`negative\` (optional, only together with a purpose).
- \`type\`: \`button\`, \`submit\` or \`reset\` (default: button).
- \`disabled\`: Disables the button (default: false).
- \`iconOnly\`: Shows only the icon, label stays accessible (default: false).
- \`iconStart\` / \`iconEnd\`: Icon before or after the label. A string is rendered as a Material icon (optional).
- \`fullWidth\`: Takes the full width of its container (default: false).
- \`handleClick\`: Called when the button is clicked.
        `,
      },
    },
  },
};

export default meta;

type Story = StoryObj<typeof meta>;

export const Default: Story = {};

export const Primary: Story = {
  args: { purpose: 'primary' },
};

export const Secondary: Story = {
  args: { purpose: 'secondary' },
};

export const Subtle: Story = {
  args: { purpose: 'subtle' },
};

export const Disabled: Story = {
  args: { purpose: 'primary', disabled: true },
};

export const DisabledSubtle: Story = {
  args: { purpose: 'subtle', disabled: true },
};

export const Positive: Story = {
  args: { purpose: 'primary', hint: 'positive' },
};

export const Negative: Story = {
  args: { purpose: 'primary', hint: 'negative' },
};

export const SubtleNegative: Story = {
  args: {
    purpose: 'subtle',
    hint: 'negative',
    label: 'Profiel verwijderen',
    iconStart: 'delete',
  },
};

export const SubtlePositive: Story = {
  args: {
    purpose: 'subtle',
    hint: 'positive',
    label: 'Opslaan',
  },
};

export const FullWidth: Story = {
  args: { purpose: 'primary', fullWidth: true },
};

export const WithIconStart: Story = {
  args: {
    purpose: 'primary',
    label: 'Zoeken',
    iconStart: <MaterialIcon name="search" />,
  },
};

export const WithIconEnd: Story = {
  args: {
    purpose: 'primary',
    label: 'Volgende',
    iconEnd: <MaterialIcon name="arrow_forward" />,
  },
};

export const IconOnly: Story = {
  args: {
    purpose: 'primary',
    label: 'Sluiten',
    iconOnly: true,
    iconStart: <MaterialIcon name="close" />,
  },
};

export const IconOnlySubtle: Story = {
  args: {
    purpose: 'subtle',
    label: 'Sluiten',
    iconOnly: true,
    iconStart: 'close',
  },
};

export const AsWebComponent: Story = {
  decorators: [withLoader(BUTTON_DEFINITION.tagName)],
  render: () => <nl-button label="Opslaan" purpose="primary" />,
};
