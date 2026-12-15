import { Textarea } from '@utrecht/component-library-react/dist';
import { AnyComponent as AC } from 'preact';
import '@utrecht/textarea-css/dist/index.css';
import './TextArea.scss';

export interface ITextareaProps {
  id?: string;
  name?: string;
  rows?: number;
  maxLength?: number;
  required?: boolean;
  disabled?: boolean;
  invalid?: boolean;
  spellcheck?: boolean;
  placeholder?: string;
  readOnly?: boolean;
}

const TextareaField: AC<ITextareaProps> = ({
  id,
  name,
  rows,
  maxLength,
  required,
  disabled,
  invalid,
  spellcheck,
  placeholder,
  readOnly,
}) => (
  <Textarea
    id={id}
    name={name}
    rows={rows}
    maxLength={maxLength}
    inputRequired={required}
    disabled={disabled}
    invalid={invalid}
    spellcheck={spellcheck}
    placeholder={placeholder}
    readOnly={readOnly}
  />
);

export default TextareaField;
