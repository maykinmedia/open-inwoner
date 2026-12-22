import { Textarea } from '@utrecht/component-library-react/dist';
import { AnyComponent as AC } from 'preact';
import '@utrecht/textarea-css/dist/index.css';
import './TextArea.scss';

const toBoolean = (value?: boolean | string) =>
  value === true || value === '' || value === 'true';

export interface ITextareaProps {
  id?: string;
  name?: string;
  rows?: number;
  maxLength?: number;
  required?: boolean | string;
  disabled?: boolean | string;
  invalid?: boolean | string;
  spellcheck?: boolean;
  placeholder?: string;
  readOnly?: boolean | string;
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
    required={toBoolean(required)}
    disabled={toBoolean(disabled)}
    invalid={toBoolean(invalid)}
    spellcheck={spellcheck}
    placeholder={placeholder}
    readOnly={toBoolean(readOnly)}
  />
);

export default TextareaField;
