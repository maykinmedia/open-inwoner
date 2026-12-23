import { Paragraph as NLDSParagraph } from '@nl-design-system-candidate/paragraph-react';
import { AnyComponent as AC } from 'preact';
import type { ParagraphComponentProps } from './constants';
import './Paragraph.scss';

const Paragraph: AC<ParagraphComponentProps> = ({ children, ...props }) => {
  return <NLDSParagraph {...props}>{children}</NLDSParagraph>;
};

export default Paragraph;
