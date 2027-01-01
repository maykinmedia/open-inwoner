import {
  Heading as NLDSHeading,
  type HeadingProps,
} from '@nl-design-system-candidate/heading-react';
import { AnyComponent as AC } from 'preact';

export type IHeadingProps = HeadingProps;

const Heading: AC<IHeadingProps> = ({ level, children, ...props }) => (
  <NLDSHeading level={Number(level) as IHeadingProps['level']} {...props}>
    {children}
  </NLDSHeading>
);

export default Heading;
