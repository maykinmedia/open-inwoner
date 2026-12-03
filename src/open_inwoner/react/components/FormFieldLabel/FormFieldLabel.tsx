import {
  FormLabel,
  type FormLabelProps,
} from '@utrecht/component-library-react/css-module';
import type { AnyComponent as AC } from 'preact';

export type IFormFieldLabelProps = FormLabelProps;

const FormFieldLabel: AC<IFormFieldLabelProps> = ({ children, ...props }) => {
  return <FormLabel {...props}>{children}</FormLabel>;
};

export default FormFieldLabel;
