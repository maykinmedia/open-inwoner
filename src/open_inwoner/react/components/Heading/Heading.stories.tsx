import { withLoader } from '@react/lib/decorators';
import type { Meta, StoryObj } from '@storybook/preact-vite';
import Heading from './Heading';
import { HEADING_DEFINITION, type IHeadingProps } from '.';

const meta: Meta<IHeadingProps> = {
  title: 'Components/Heading',
  decorators: [withLoader(HEADING_DEFINITION.tagName)],
  component: Heading,
  parameters: {
    layout: 'padded',
    docs: {
      description: {
        component: `
Heading is a web component (\`<nl-heading>\`) that renders a heading using the NL Design System. It supports all six heading levels, from \`h1\` to \`h6\`.

**Features:**
- Heading levels (\`h1\` – \`h6\`)
- Visual style can differ from the semantic level via \`appearance\`

**Props:**
- \`level\`: Heading level, \`1\` to \`6\`.
- \`appearance\`: Visual style, \`level-1\` to \`level-6\` (optional). Use this when a heading must look larger or smaller than its level, without breaking the document structure.

**Usage:**
\`\`\`html
<nl-heading level="1">Page title</nl-heading>
<nl-heading level="2">Section title</nl-heading>
<nl-heading level="3" appearance="level-2">Looks like h2, is h3</nl-heading>
\`\`\`
        `,
      },
    },
  },
};

export default meta;

type Story = StoryObj<typeof Heading>;

export const Heading1: Story = {
  render: () => <nl-heading level={1}>Welkom bij open inwoner</nl-heading>,
};

export const Heading2: Story = {
  render: () => <nl-heading level={2}>Welkom bij open inwoner</nl-heading>,
};

export const Heading3: Story = {
  render: () => <nl-heading level={3}>Welkom bij open inwoner</nl-heading>,
};

export const Heading4: Story = {
  render: () => <nl-heading level={4}>Welkom bij open inwoner</nl-heading>,
};

export const Heading5: Story = {
  render: () => <nl-heading level={5}>Welkom bij open inwoner</nl-heading>,
};

export const Heading6: Story = {
  render: () => <nl-heading level={6}>Welkom bij open inwoner</nl-heading>,
};

export const HeadingWithAppearance: Story = {
  render: () => (
    <>
      <nl-heading level={3}>Welkom bij open inwoner h3</nl-heading>
      <nl-heading level={4} appearance="level-3">
        Welkom bij open inwoner h4
      </nl-heading>
    </>
  ),
};

export const AllLevels: Story = {
  render: () => (
    <>
      <nl-heading level={1}>Heading 1</nl-heading>
      <nl-heading level={2}>Heading 2</nl-heading>
      <nl-heading level={3}>Heading 3</nl-heading>
      <nl-heading level={4}>Heading 4</nl-heading>
      <nl-heading level={5}>Heading 5</nl-heading>
      <nl-heading level={6}>Heading 6</nl-heading>
    </>
  ),
};
