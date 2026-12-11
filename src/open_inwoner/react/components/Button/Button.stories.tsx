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
    purpose: 'primary',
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
      description: 'Visual style of the button.',
      control: 'radio',
      options: ['primary', 'secondary', 'subtle'],
      table: {
        type: { summary: "'primary' | 'secondary' | 'subtle'" },
        defaultValue: { summary: 'primary' },
      },
    },
    hint: {
      description: 'Positive or negative variant of the purpose.',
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
- Primary, secondary and subtle purpose
- Positive and negative hint
- Icon before or after the label, or icon-only
- Disabled state with \`aria-disabled\`, so the button stays focusable. With \`type="submit"\` the real \`disabled\` attribute is used.

**Props:**
- \`label\`: Text of the button. Can also be passed as children.
- \`purpose\`: \`primary\`, \`secondary\` or \`subtle\` (default: primary).
- \`hint\`: \`positive\` or \`negative\` (optional).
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

export const Primary: Story = {};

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
  args: { hint: 'positive' },
};

export const Negative: Story = {
  args: { hint: 'negative' },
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
  args: { fullWidth: true },
};

export const WithIconStart: Story = {
  args: {
    label: 'Zoeken',
    iconStart: <MaterialIcon name="search" />,
  },
};

export const WithIconEnd: Story = {
  args: {
    label: 'Volgende',
    iconEnd: <MaterialIcon name="arrow_forward" />,
  },
};

export const IconOnly: Story = {
  args: {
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

export const UnderlineHover: Story = {
  args: { purpose: 'subtle', underline: 'hover', label: 'Meer informatie' },
};

export const AsWebComponent: Story = {
  decorators: [withLoader(BUTTON_DEFINITION.tagName)],
  render: () => <nl-button label="Opslaan" purpose="primary" />,
};
