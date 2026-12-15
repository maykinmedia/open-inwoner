import {
  FormLabel,
  type FormLabelProps,
} from '@utrecht/component-library-react/css-module';
import type { AnyComponent as AC } from 'preact';

export type IFormFieldLabelProps = FormLabelProps & {
  label?: string;
};

const FormFieldLabel: AC<IFormFieldLabelProps> = ({
  label,
  children,
  ...props
}) => <FormLabel {...props}>{label ?? children}</FormLabel>;

export default FormFieldLabel;
