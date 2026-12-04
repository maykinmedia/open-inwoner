import { FileInput } from '@amsterdam/design-system-react';
import { AnyComponent as AC } from 'preact';
import './FileInput.scss';

import '@amsterdam/design-system-css/dist/file-input/file-input.css';

export interface IFileInputProps {
  id?: string;
  name?: string;
  accept?: string;
  multiple?: boolean;
  required?: boolean;
  disabled?: boolean;
  invalid?: boolean;
}

const FileInputField: AC<IFileInputProps> = ({
  id,
  name,
  accept,
  multiple = false,
  required = false,
  disabled = false,
  invalid = false,
}) => {
  return (
    <FileInput
      className="oip-file-input"
      id={id}
      name={name}
      accept={accept}
      multiple={multiple}
      required={required}
      disabled={disabled}
      aria-invalid={invalid || undefined}
    />
  );
};

export default FileInputField;
