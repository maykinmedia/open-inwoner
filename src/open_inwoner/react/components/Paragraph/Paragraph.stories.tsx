import { withLoader } from '@react/lib/decorators';
import { waitForCustomElement } from '@react/lib/testing';
import type { Meta, StoryObj } from '@storybook/preact-vite';
import { expect } from 'storybook/test';

import {
  PARAGRAPH_DEFINITION,
  ParagraphPropsSchema,
  type IParagraphProps,
} from '.';

/** The web component props, plus the text rendered inside the paragraph. */
type ParagraphStoryArgs = IParagraphProps & { text: string };

const meta: Meta<ParagraphStoryArgs> = {
  title: 'Components / Paragraph',
  decorators: [withLoader(PARAGRAPH_DEFINITION.tagName)],
  tags: ['Shadow DOM', 'Web Component'],
  parameters: {
    layout: 'padded',
  },
  argTypes: {
    purpose: {
      control: 'select',
      // Taken from the schema, so the control matches the allowed values.
      options: [
        undefined,
        ...ParagraphPropsSchema.shape.purpose.unwrap().options,
      ],
    },
    className: { control: 'text' },
    text: { control: 'text' },
  },
  args: {
    text: "Pa's wijze lynx bezag vroom het fikse aquaduct.",
  },
  render: ({ purpose, className, text }) => (
    <nl-paragraph purpose={purpose} class-name={className}>
      {text}
    </nl-paragraph>
  ),
};

export default meta;

type Story = StoryObj<typeof meta>;

/**
 * Default paragraph rendering.
 */
export const Default: Story = {
  play: async ({ canvasElement, step }) => {
    const paragraph = await waitForCustomElement(canvasElement, 'nl-paragraph');
    const sr = paragraph.shadowRoot!;

    await step('renders paragraph element in shadow DOM', async () => {
      await expect(sr.querySelector('p')).toBeInTheDocument();
    });
  },
};

/**
 * Lead paragraph, bedoeld als inleidende tekst met meer nadruk.
 */
export const Lead: Story = {
  args: {
    purpose: 'lead',
    text: 'Dit is een lead paragraph, bedoeld als inleidende tekst met meer nadruk.',
  },
  play: async ({ canvasElement, step }) => {
    const paragraph = await waitForCustomElement(canvasElement, 'nl-paragraph');
    const sr = paragraph.shadowRoot!;

    await step('renders nl-paragraph--lead class', async () => {
      await expect(sr.querySelector('p')).toHaveClass('nl-paragraph--lead');
    });
  },
};

/**
 * Muted paragraph met de OIP-specifieke modifier class.
 */
export const Muted: Story = {
  args: {
    className: 'nl-paragraph--oip-muted',
    text: 'Dit is een muted paragraph met de OIP-specifieke modifier class.',
  },
  play: async ({ canvasElement, step }) => {
    const paragraph = await waitForCustomElement(canvasElement, 'nl-paragraph');
    const sr = paragraph.shadowRoot!;

    await step('renders nl-paragraph--oip-muted class', async () => {
      await expect(sr.querySelector('p')).toHaveClass(
        'nl-paragraph--oip-muted'
      );
    });
  },
};
